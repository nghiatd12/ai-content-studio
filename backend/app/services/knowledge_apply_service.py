from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, selectinload

from app.core.storage import ensure_project_storage
from app.models import (
    ContentStyleApplication,
    CreativeBrief,
    CreativeTechnique,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectStatus,
    ProjectType,
    ProviderCapability,
    Script,
    ScriptApprovalStatus,
    ScriptVersion,
    StyleCollection,
    StyleCollectionTechnique,
    UsageLedger,
    VideoTranscript,
)
from app.providers.base import ProviderError, TextGenerationProvider
from app.schemas.knowledge_apply import (
    APPLICATION_MODE_LABELS,
    ApplyKnowledgeToProjectRequest,
    ApplyKnowledgeToProjectResponse,
    ContentStyleApplicationResponse,
    OriginalityCheckResult,
    RetrievePreviewRequest,
    RetrievePreviewResponse,
    RetrievedTechniqueContext,
    StructuredKnowledgeAppliedOutput,
)
from app.services import kb_service, knowledge_service
from app.services.prompts import CONTENT_MODE_GUIDANCE, PLATFORM_GUIDANCE

SYSTEM_INSTRUCTION_APPLY_KNOWLEDGE = """Bạn là Đạo diễn Sáng tạo & Biên kịch của AI Content Studio.
Nhiệm vụ của bạn là tạo Content Brief, kịch bản lời dẫn từng phân đoạn và đề xuất Storyboard HOÀN TOÀN NGUYÊN BẢN cho một CHỦ ĐỀ MỚI bằng cách vận dụng các KỸ THUẬT SÁNG TẠO đã được truy xuất từ Kho kiến thức cá nhân (RAG).

QUY TẮC BẮT BUỘC VỀ TÍNH NGUYÊN BẢN & TRUNG THỰC:
1. Viết hoàn toàn bằng ngôn ngữ mục tiêu (mặc định là tiếng Việt sắc sảo, tự nhiên).
2. TUYỆT ĐỐI KHÔNG sao chép nguyên văn câu chữ, lời thoại, cốt truyện, nhân vật hay cảnh quay đặc trưng của video tham khảo nguồn. Chỉ học NGUYÊN LÝ KỸ THUẬT (cách mở Hook, nhịp dựng, góc máy, ánh sáng, cấu trúc storytelling, âm thanh).
3. Chỉ áp dụng đúng theo phạm vi `application_mode` được chọn (`CAMERA`, `EDITING`, `VISUAL`, `STORYTELLING`, `AUDIO`, hoặc `COMBINED`).
4. Trong MỖI phân đoạn (`applied_technique_notes`) và trong bảng `technique_applications`, phải giải thích minh bạch kỹ thuật nào từ Kho kiến thức đã được áp dụng ở đâu và áp dụng như thế nào.
5. Không bịa đặt URL, nghiên cứu khoa học hay số liệu thống kê; mọi thông tin chuyên môn cần xác minh phải ghi vào `fact_check_warnings`.
6. Chỉ trả về đúng JSON tuân thủ schema StructuredKnowledgeAppliedOutput."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _summarize_craft_for_mode(tech: CreativeTechnique, mode: str) -> tuple[str, float]:
    """Return craft description focused on `application_mode` plus a relevance score."""
    parts: list[str] = []
    score = 1.0 + (tech.user_rating * 0.2)

    def add(label: str, val: str, weight: float) -> None:
        nonlocal score
        if val and val.strip():
            parts.append(f"{label}: {val.strip()}")
            score += weight

    if mode in ("CAMERA", "COMBINED"):
        add("Kỹ thuật quay", tech.camera_technique, 2.0 if mode == "CAMERA" else 0.8)
        add("Bố cục khung hình", tech.shot_composition, 1.8 if mode == "CAMERA" else 0.6)
        add("Chuyển động camera", tech.camera_movement, 2.0 if mode == "CAMERA" else 0.8)
    if mode in ("EDITING", "COMBINED"):
        add("Nhịp dựng", tech.editing_rhythm, 2.2 if mode == "EDITING" else 0.8)
        add("Kỹ thuật chuyển cảnh", tech.transition_technique, 2.0 if mode == "EDITING" else 0.7)
    if mode in ("VISUAL", "COMBINED"):
        add("Ánh sáng", tech.lighting, 2.0 if mode == "VISUAL" else 0.8)
        add("Chỉnh màu", tech.color_grading, 2.0 if mode == "VISUAL" else 0.8)
        add("Phụ đề / chữ", tech.subtitle_treatment, 1.2 if mode == "VISUAL" else 0.4)
    if mode in ("STORYTELLING", "COMBINED"):
        add("Cấu trúc kể chuyện", tech.storytelling_pattern, 2.2 if mode == "STORYTELLING" else 0.9)
    if mode in ("AUDIO", "COMBINED"):
        add("Âm thanh / nhạc", tech.audio_pattern, 2.2 if mode == "AUDIO" else 0.8)

    # Category bonus matching mode
    mode_cat_bonus = {
        "CAMERA": {"camera-movement", "ai-film"},
        "EDITING": {"fast-paced-editing"},
        "VISUAL": {"color-grading", "documentary", "minimalist-videos", "cinematic-daily-vlog"},
        "STORYTELLING": {"storytelling", "emotional-storytelling", "educational-videos"},
        "AUDIO": {"sound-design"},
    }
    if tech.category in mode_cat_bonus.get(mode, set()):
        score += 1.5

    if tech.source_reference_video_id:
        score += 0.4  # Slight boost for evidence-backed techniques

    if not parts and tech.explanation:
        parts.append(tech.explanation.strip())

    return " | ".join(parts), round(score, 2)


def retrieve_knowledge_context(
    db: Session,
    payload: RetrievePreviewRequest,
) -> RetrievePreviewResponse:
    selected_styles: list[StyleCollection] = []
    if payload.style_ids:
        selected_styles = (
            db.query(StyleCollection)
            .options(
                selectinload(StyleCollection.technique_links)
                .selectinload(StyleCollectionTechnique.technique)
                .selectinload(CreativeTechnique.source_reference_video),
                selectinload(StyleCollection.sources),
            )
            .filter(
                StyleCollection.id.in_(payload.style_ids),
                StyleCollection.is_archived.is_(False),
            )
            .all()
        )

    by_tech_id: dict[str, tuple[CreativeTechnique, str, list[str], list[str]]] = {}

    # 1. Techniques from user-selected StyleCollections
    for style in selected_styles:
        for lnk in style.technique_links or []:
            tech = lnk.technique
            if not tech or tech.is_archived:
                continue
            if tech.id not in by_tech_id:
                by_tech_id[tech.id] = (tech, "USER_SELECTED_STYLE", [style.id], [style.name])
            else:
                existing_tech, src_kind, s_ids, s_names = by_tech_id[tech.id]
                if style.id not in s_ids:
                    s_ids.append(style.id)
                    s_names.append(style.name)
                by_tech_id[tech.id] = (existing_tech, src_kind, s_ids, s_names)

    # 2. Directly user-selected CreativeTechniques
    if payload.technique_ids:
        direct_techs = (
            db.query(CreativeTechnique)
            .options(selectinload(CreativeTechnique.source_reference_video))
            .filter(
                CreativeTechnique.id.in_(payload.technique_ids),
                CreativeTechnique.is_archived.is_(False),
            )
            .all()
        )
        for tech in direct_techs:
            if tech.id not in by_tech_id:
                by_tech_id[tech.id] = (tech, "USER_SELECTED_TECHNIQUE", [], [])

    # 3. Optional SQLite FTS5 topic retrieval to surface related techniques
    fts_added = 0
    if payload.include_fts_suggestions and payload.topic.strip():
        fts_res = kb_service.search_knowledge_fts5(db, q=payload.topic.strip())
        for item in fts_res.techniques[:6]:
            if item.id in by_tech_id:
                continue
            tech = kb_service.get_technique(db, item.id)
            if tech and not tech.is_archived:
                by_tech_id[tech.id] = (tech, "FTS5_TOPIC_MATCH", [], [])
                fts_added += 1
            if fts_added >= 4:
                break

    contexts: list[RetrievedTechniqueContext] = []
    source_video_ids: set[str] = set()

    for style in selected_styles:
        for s in style.sources or []:
            source_video_ids.add(s.reference_video_id)

    for tech, src_kind, s_ids, s_names in by_tech_id.values():
        craft_summary, score = _summarize_craft_for_mode(tech, payload.application_mode)
        if src_kind == "USER_SELECTED_STYLE":
            score += 2.0
        elif src_kind == "USER_SELECTED_TECHNIQUE":
            score += 2.5
        if tech.source_reference_video_id:
            source_video_ids.add(tech.source_reference_video_id)
        contexts.append(
            RetrievedTechniqueContext(
                technique_id=tech.id,
                name=tech.name,
                category=tech.category,
                category_label=kb_service.category_label(tech.category),
                explanation=tech.explanation,
                when_to_use=tech.when_to_use,
                do_notes=tech.do_notes,
                dont_notes=tech.dont_notes,
                craft_summary=craft_summary,
                prompt_fragment=tech.prompt_fragment,
                retrieval_source=src_kind,  # type: ignore[arg-type]
                relevance_score=round(score, 2),
                style_ids=s_ids,
                style_names=s_names,
                source_reference_video_id=tech.source_reference_video_id,
                source_video_title=tech.source_reference_video.title if tech.source_reference_video else None,
                evidence_start_ms=tech.evidence_start_ms,
                evidence_end_ms=tech.evidence_end_ms,
            )
        )

    contexts.sort(key=lambda c: c.relevance_score, reverse=True)
    contexts = contexts[: payload.max_techniques]

    return RetrievePreviewResponse(
        application_mode=payload.application_mode,
        application_mode_label=APPLICATION_MODE_LABELS.get(payload.application_mode, payload.application_mode),
        selected_styles_count=len(selected_styles),
        total_retrieved_techniques=len(contexts),
        fts5_suggested_count=sum(1 for c in contexts if c.retrieval_source == "FTS5_TOPIC_MATCH"),
        source_videos_count=len(source_video_ids),
        techniques=contexts,
    )


# ---------- Server-Side Originality Guard ----------


def _word_shingles(text: str, n: int = 6) -> set[tuple[str, ...]]:
    folded = kb_service.fold_vietnamese(text.lower())
    words = re.findall(r"[a-z0-9]+", folded)
    if len(words) < n:
        return {tuple(words)} if words else set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def check_originality_against_sources(
    db: Session,
    generated_narration: str,
    reference_video_ids: set[str],
    *,
    strictness: str = "HIGH",
) -> OriginalityCheckResult:
    if not reference_video_ids:
        return OriginalityCheckResult(
            strictness=strictness,
            checked_source_transcripts=0,
            max_source_overlap_percent=0.0,
            passed=True,
            warnings=[],
            summary="Các kỹ thuật áp dụng không gắn transcript video nguồn cục bộ; đã áp dụng ràng buộc nguyên bản trong prompt.",
        )

    transcripts = (
        db.query(VideoTranscript)
        .filter(VideoTranscript.reference_video_id.in_(list(reference_video_ids)))
        .all()
    )
    gen_shingles = _word_shingles(generated_narration, n=6)
    if not transcripts or not gen_shingles:
        return OriginalityCheckResult(
            strictness=strictness,
            checked_source_transcripts=len(transcripts),
            max_source_overlap_percent=0.0,
            passed=True,
            warnings=[],
            summary="Không phát hiện trùng lặp lời thoại với transcript nguồn.",
        )

    max_ratio = 0.0
    warnings: list[str] = []
    threshold_pct = 8.0 if strictness == "HIGH" else 15.0

    for tr in transcripts:
        src_shingles = _word_shingles(tr.full_text or "", n=6)
        if not src_shingles:
            continue
        overlap = gen_shingles.intersection(src_shingles)
        ratio_pct = round((len(overlap) / max(len(gen_shingles), 1)) * 100.0, 2)
        if ratio_pct > max_ratio:
            max_ratio = ratio_pct
        if ratio_pct >= threshold_pct:
            sample = " ".join(next(iter(overlap)))
            warnings.append(
                f"Phát hiện độ trùng cụm từ {ratio_pct}% với transcript video nguồn (ví dụ: '{sample}'). "
                "Vui lòng biên tập lại trước khi duyệt kịch bản."
            )

    passed = max_ratio < threshold_pct
    summary = (
        f"Đã đối chiếu với {len(transcripts)} transcript video nguồn: tỷ lệ trùng cụm từ cao nhất là {max_ratio}% "
        f"(ngưỡng kiểm soát < {threshold_pct:.0f}% — Đạt nguyên bản)."
        if passed
        else f"Cảnh báo nguyên bản: tỷ lệ trùng cụm từ đạt {max_ratio}% (>= {threshold_pct:.0f}%). Cần rà soát và viết lại các đoạn trùng."
    )

    return OriginalityCheckResult(
        strictness=strictness,
        checked_source_transcripts=len(transcripts),
        max_source_overlap_percent=max_ratio,
        passed=passed,
        warnings=warnings,
        summary=summary,
    )


# ---------- Apply Learned Knowledge -> Create Real Knowledge Project ----------


def _build_apply_prompt(
    payload: ApplyKnowledgeToProjectRequest,
    retrieved: RetrievePreviewResponse,
) -> str:
    mode_label = APPLICATION_MODE_LABELS.get(payload.application_mode, payload.application_mode)
    content_mode_hint = CONTENT_MODE_GUIDANCE.get(
        payload.content_mode.value, CONTENT_MODE_GUIDANCE["KNOWLEDGE_BASED"]
    )
    platform_hint = PLATFORM_GUIDANCE.get(payload.platform.value, PLATFORM_GUIDANCE["OTHER"])

    lines: list[str] = [
        f"CHỦ ĐỀ MỚI CẦN SÁNG TẠO: {payload.topic}",
        f"Tiêu đề gợi ý ban đầu: {payload.title or '(AI tự đề xuất tiêu đề hấp dẫn, trung thực)'}",
        f"Danh mục: {payload.category} | Khán giả mục tiêu: {payload.target_audience}",
        f"Nền tảng & Khung hình: {payload.platform.value} ({payload.aspect_ratio}) — {platform_hint}",
        f"Thời lượng mục tiêu: {payload.target_duration_sec} giây (~{payload.target_duration_sec / 60:.1f} phút)",
        f"Ngôn ngữ: {payload.language} | Giọng điệu: {payload.tone} | Phong cách lời dẫn: {payload.narration_style}",
        f"Chế độ nội dung: {content_mode_hint}",
        f"PHẠM VI ÁP DỤNG KIẾN THỨC: {payload.application_mode} — {mode_label}",
        f"MỨC KIỂM SOÁT NGUYÊN BẢN: {payload.originality_strictness} (tuyệt đối không sao chép câu chữ/cảnh gốc)",
    ]
    if payload.additional_instructions:
        lines.append(f"Hướng dẫn bổ sung của người dùng: {payload.additional_instructions}")

    lines.append("\n=== KỸ THUẬT & PHONG CÁCH ĐƯỢC TRUY XUẤT TỪ KHO KIẾN THỨC CÁ NHÂN (RAG) ===")
    for idx, t in enumerate(retrieved.techniques, start=1):
        origin_label = (
            f"Bộ sưu tập: {', '.join(t.style_names)}"
            if t.style_names
            else ("Người dùng chọn trực tiếp" if t.retrieval_source == "USER_SELECTED_TECHNIQUE" else "Gợi ý FTS5 theo chủ đề")
        )
        src_hint = f" | Video nguồn: {t.source_video_title}" if t.source_video_title else ""
        lines.append(f"\n{idx}. [{t.category_label}] {t.name} ({origin_label}{src_hint})")
        if t.explanation:
            lines.append(f"   - Cơ chế: {t.explanation}")
        if t.craft_summary:
            lines.append(f"   - Thông số kỹ thuật: {t.craft_summary}")
        if t.do_notes:
            lines.append(f"   - Nên làm: {t.do_notes}")
        if t.dont_notes:
            lines.append(f"   - Cần tránh: {t.dont_notes}")
        if t.prompt_fragment:
            lines.append(f"   - Gợi ý prompt phong cách: {t.prompt_fragment}")

    lines.append(
        "\nYÊU CẦU ĐẦU RA: Viết Content Brief, Kịch bản từng phân đoạn (ghi rõ applied_technique_notes), "
        "Đề xuất Storyboard nhiều cảnh và Bảng giải thích technique_applications bằng tiếng Việt, hoàn toàn nguyên bản."
    )
    return "\n".join(lines)


def apply_knowledge_to_project(
    db: Session,
    payload: ApplyKnowledgeToProjectRequest,
    provider: TextGenerationProvider,
) -> ApplyKnowledgeToProjectResponse:
    preview = retrieve_knowledge_context(
        db,
        RetrievePreviewRequest(
            topic=payload.topic,
            style_ids=payload.style_ids,
            technique_ids=payload.technique_ids,
            application_mode=payload.application_mode,
            include_fts_suggestions=payload.include_fts_suggestions,
            max_techniques=12,
        ),
    )
    if not preview.techniques:
        raise ValueError(
            "Chưa có kỹ thuật hoặc bộ sưu tập phong cách nào được chọn/truy xuất. "
            "Hãy chọn ít nhất 1 bộ sưu tập hoặc kỹ thuật trong Kho kiến thức sáng tạo trước khi tạo nội dung."
        )

    # Create standard Knowledge project persisted in SQLite
    initial_title = (payload.title or payload.topic[:120]).strip()
    project = Project(
        title=initial_title,
        project_type=ProjectType.KNOWLEDGE.value,
        status=ProjectStatus.RESEARCHING.value,
        description=f"Tạo từ Kho kiến thức sáng tạo ({APPLICATION_MODE_LABELS.get(payload.application_mode, payload.application_mode)}).",
        platform=payload.platform.value,
        aspect_ratio=payload.aspect_ratio,
        target_duration_sec=payload.target_duration_sec,
        language=payload.language,
    )
    db.add(project)
    db.flush()

    style_summary_label = ", ".join(
        sorted({name for t in preview.techniques for name in t.style_names})
    ) or "Kỹ thuật sáng tạo cá nhân"

    brief = CreativeBrief(
        project_id=project.id,
        topic=payload.topic.strip(),
        category=payload.category,
        target_audience=payload.target_audience,
        tone=payload.tone,
        content_mode=payload.content_mode.value,
        narration_style=payload.narration_style,
        visual_style=style_summary_label[:120],
        additional_instructions=payload.additional_instructions,
    )
    db.add(brief)

    script = Script(
        project_id=project.id,
        approval_status=ScriptApprovalStatus.DRAFT.value,
    )
    db.add(script)
    db.flush()

    job = GenerationJob(
        project_id=project.id,
        job_type="KNOWLEDGE_APPLIED_GENERATION",
        provider=provider.capabilities.provider_key,
        model=payload.model_override,
        input_json={
            "topic": payload.topic,
            "style_ids": payload.style_ids,
            "technique_ids": payload.technique_ids,
            "application_mode": payload.application_mode,
            "retrieved_technique_ids": [t.technique_id for t in preview.techniques],
        },
        status=JobStatus.RUNNING.value,
        progress=20,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="STARTED",
            message=f"Truy xuất {len(preview.techniques)} kỹ thuật sáng tạo và gọi Gemini tạo kịch bản nguyên bản.",
        )
    )
    db.commit()
    ensure_project_storage(project.id)

    prompt = _build_apply_prompt(payload, preview)
    try:
        result = provider.generate_structured(
            system_instruction=SYSTEM_INSTRUCTION_APPLY_KNOWLEDGE,
            prompt=prompt,
            response_schema=StructuredKnowledgeAppliedOutput,
            model=payload.model_override,
            temperature=0.75,
        )
    except ProviderError as err:
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = err.code
        job.error_message = err.message
        job.completed_at = _utcnow()
        project.status = ProjectStatus.DRAFT.value
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=err.message))
        db.commit()
        raise

    structured = result.data

    # Server-side Originality Guard against source video transcripts
    source_ref_ids = {
        t.source_reference_video_id for t in preview.techniques if t.source_reference_video_id
    }
    full_narration = "\n".join(s.narration_text for s in structured.narration_sections)
    originality_check = check_originality_against_sources(
        db,
        full_narration,
        source_ref_ids,
        strictness=payload.originality_strictness,
    )

    sections_dicts = [s.model_dump() for s in structured.narration_sections]
    storyboard_dicts = [sc.model_dump() for sc in structured.storyboard_proposals]
    brief_dict = structured.content_brief.model_dump()
    brief_dict["suggested_title"] = structured.suggested_title
    brief_dict["grounding_limitation_note"] = structured.grounding_limitation_note
    brief_dict["application_mode"] = payload.application_mode
    brief_dict["application_mode_label"] = preview.application_mode_label
    brief_dict["originality_statement"] = structured.originality_statement
    brief_dict["originality_check"] = originality_check.model_dump()
    brief_dict["storyboard_proposals"] = storyboard_dicts

    warnings_dicts = [w.model_dump() for w in structured.fact_check_warnings]
    for orig_warn in originality_check.warnings:
        warnings_dicts.append(
            {
                "claim": "Cảnh báo trùng lặp văn bản với nguồn tham khảo",
                "reason": orig_warn,
                "verification_status": "NEEDS_VERIFICATION",
                "suggested_check": "Viết lại câu chữ bị trùng để bảo đảm tính nguyên bản 100%.",
            }
        )

    final_title = payload.title.strip() if (payload.title and payload.title.strip()) else (structured.suggested_title or initial_title)
    project.title = final_title[:255]

    version = ScriptVersion(
        script_id=script.id,
        version_no=1,
        title=project.title,
        content_brief_json=brief_dict,
        structured_sections_json=sections_dicts,
        full_text=knowledge_service.compose_full_text(sections_dicts),
        fact_check_warnings_json=warnings_dicts,
        generation_metadata_json={
            "provider": result.provider,
            "model": result.model,
            "job_id": job.id,
            "source": "LEARNED_KNOWLEDGE_RAG",
            "application_mode": payload.application_mode,
            "retrieved_count": len(preview.techniques),
            "usage": result.usage.to_dict(),
            "generated_at_utc": _utcnow().isoformat(),
        },
        change_summary=f"Tạo từ Kho kiến thức ({preview.application_mode_label}) · {result.model}",
    )
    db.add(version)
    db.flush()

    script.current_version_id = version.id
    script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
    script.updated_at = _utcnow()
    project.status = ProjectStatus.SCRIPT_REVIEW.value
    project.updated_at = _utcnow()

    # Persist ContentStyleApplication provenance rows linking project -> styles/techniques
    tech_by_name = {t.name.lower(): t for t in preview.techniques}
    created_apps: list[ContentStyleApplication] = []
    for app_item in structured.technique_applications:
        matched = tech_by_name.get(app_item.technique_name.lower())
        if matched is None:
            # Fuzzy fallback by substring match
            matched = next(
                (
                    t
                    for t in preview.techniques
                    if app_item.technique_name.lower() in t.name.lower()
                    or t.name.lower() in app_item.technique_name.lower()
                ),
                preview.techniques[0],
            )
        row = ContentStyleApplication(
            project_id=project.id,
            script_version_id=version.id,
            collection_id=matched.style_ids[0] if matched.style_ids else None,
            technique_id=matched.technique_id,
            application_mode=payload.application_mode,
            technique_name=app_item.technique_name[:255],
            style_name=(matched.style_names[0] if matched.style_names else app_item.source_knowledge_name or None),
            source_video_title=matched.source_video_title,
            applied_to_section=app_item.where_applied[:255],
            how_applied=app_item.how_applied,
            evidence_timestamp_ms=matched.evidence_start_ms,
        )
        db.add(row)
        created_apps.append(row)

    # Increment usage_count on used StyleCollections
    used_style_ids = set(payload.style_ids) | {
        sid for t in preview.techniques for sid in t.style_ids
    }
    if used_style_ids:
        used_styles = db.query(StyleCollection).filter(StyleCollection.id.in_(list(used_style_ids))).all()
        for s in used_styles:
            s.usage_count += 1

    job.model = result.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = result.usage.to_dict()
    job.output_json = {
        "project_id": project.id,
        "script_version_id": version.id,
        "applications_count": len(created_apps),
        "originality_passed": originality_check.passed,
    }
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Đã tạo dự án '{project.title}' áp dụng {len(created_apps)} kỹ thuật sáng tạo.",
        )
    )
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=result.provider,
            model=result.model,
            capability=ProviderCapability.TEXT.value,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            total_tokens=result.usage.total_tokens,
            usage_units_json=result.usage.raw,
            estimated_cost_usd=None,
            actual_cost_usd=None,
            currency="USD",
            price_source="UNCONFIGURED",
        )
    )
    db.commit()
    db.expire_all()

    reloaded_project = knowledge_service.get_project_or_404(db, project.id)
    assert reloaded_project is not None and reloaded_project.script is not None
    apps_rows = (
        db.query(ContentStyleApplication)
        .filter(ContentStyleApplication.project_id == project.id)
        .order_by(ContentStyleApplication.created_at.asc())
        .all()
    )

    return ApplyKnowledgeToProjectResponse(
        project_id=reloaded_project.id,
        project_title=reloaded_project.title,
        project_status=reloaded_project.status,
        application_mode=payload.application_mode,
        application_mode_label=preview.application_mode_label,
        script=knowledge_service.serialize_script(reloaded_project.script),
        storyboard_proposals=storyboard_dicts,
        applications=[ContentStyleApplicationResponse.model_validate(a) for a in apps_rows],
        retrieved_techniques=preview.techniques,
        originality_check=originality_check,
        originality_statement=structured.originality_statement,
        job_id=job.id,
        provider=result.provider,
        model=result.model,
        usage=result.usage.to_dict(),
    )


def list_project_style_applications(
    db: Session, project_id: str
) -> list[ContentStyleApplicationResponse]:
    rows = (
        db.query(ContentStyleApplication)
        .filter(ContentStyleApplication.project_id == project_id)
        .order_by(ContentStyleApplication.created_at.asc())
        .all()
    )
    return [ContentStyleApplicationResponse.model_validate(r) for r in rows]
