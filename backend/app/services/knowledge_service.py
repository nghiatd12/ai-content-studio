from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, selectinload

from app.core.storage import ensure_project_storage
from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    CreativeBrief,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectStatus,
    ProviderCapability,
    ResearchSource,
    Script,
    ScriptApprovalStatus,
    ScriptVersion,
    UsageLedger,
)
from app.providers.base import ProviderError, TextGenerationProvider
from app.schemas.project import (
    ProjectCreate,
    ProjectDetailResponse,
    ProjectListItem,
    ProjectUpdate,
    ResearchSourceCreate,
)
from app.schemas.script import (
    ApproveScriptRequest,
    CreateVersionRequest,
    GenerateScriptRequest,
    GenerateScriptResponse,
    RewriteSectionRequest,
    RewriteSectionResponse,
    ScriptResponse,
    ScriptUpdateRequest,
    ScriptVersionResponse,
    SectionRewriteOutput,
    StructuredKnowledgeScriptOutput,
)
from app.services.prompts import (
    SYSTEM_INSTRUCTION_KNOWLEDGE,
    build_knowledge_script_prompt,
    build_section_rewrite_prompt,
)
from app.services.workflow import validate_project_transition


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def count_words(text: str) -> int:
    return len([w for w in text.split() if w.strip()])


def compose_full_text(sections: list[dict[str, Any]]) -> str:
    chunks: list[str] = []
    for idx, sec in enumerate(sections, start=1):
        label = sec.get("label") or f"Phân đoạn {idx}"
        time_range = sec.get("time_range") or ""
        narration = (sec.get("narration_text") or "").strip()
        visual = (sec.get("visual_suggestion") or "").strip()
        header = f"## {idx:02d}. {label}" + (f" ({time_range})" if time_range else "")
        body = narration
        if visual:
            body += f"\n[Gợi ý hình ảnh: {visual}]"
        chunks.append(f"{header}\n{body}")
    return "\n\n".join(chunks)


def serialize_script_version(version: ScriptVersion) -> ScriptVersionResponse:
    narration_only = " ".join(
        (s.get("narration_text") or "") for s in (version.structured_sections_json or [])
    )
    wc = count_words(narration_only) if narration_only.strip() else count_words(version.full_text or "")
    return ScriptVersionResponse(
        id=version.id,
        script_id=version.script_id,
        version_no=version.version_no,
        title=version.title,
        content_brief_json=version.content_brief_json or {},
        structured_sections_json=version.structured_sections_json or [],
        full_text=version.full_text or "",
        fact_check_warnings_json=version.fact_check_warnings_json or [],
        generation_metadata_json=version.generation_metadata_json or {},
        change_summary=version.change_summary,
        created_at=version.created_at,
        word_count=wc,
    )


def serialize_script(script: Script) -> ScriptResponse:
    versions = sorted(script.versions, key=lambda v: v.version_no, reverse=True)
    serialized_versions = [serialize_script_version(v) for v in versions]
    current = next(
        (v for v in serialized_versions if v.id == script.current_version_id),
        serialized_versions[0] if serialized_versions else None,
    )
    return ScriptResponse(
        id=script.id,
        project_id=script.project_id,
        current_version_id=script.current_version_id,
        approval_status=script.approval_status,
        updated_at=script.updated_at,
        current_version=current,
        versions=serialized_versions,
    )


def get_project_or_404(db: Session, project_id: str) -> Project | None:
    return (
        db.query(Project)
        .options(
            selectinload(Project.brief),
            selectinload(Project.sources),
            selectinload(Project.script).selectinload(Script.versions),
            selectinload(Project.approvals),
            selectinload(Project.jobs),
        )
        .filter(Project.id == project_id, Project.is_deleted.is_(False))
        .first()
    )


def _reload_project(db: Session, project_id: str) -> Project:
    db.expire_all()
    loaded = get_project_or_404(db, project_id)
    assert loaded is not None
    return loaded


def list_projects(
    db: Session,
    *,
    project_type: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> list[ProjectListItem]:
    query = (
        db.query(Project)
        .options(
            selectinload(Project.brief),
            selectinload(Project.script).selectinload(Script.versions),
        )
        .filter(Project.is_deleted.is_(False))
    )
    if project_type:
        query = query.filter(Project.project_type == project_type)
    if status:
        query = query.filter(Project.status == status)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(Project.title.ilike(like))

    projects = query.order_by(Project.updated_at.desc()).all()
    results: list[ProjectListItem] = []
    for p in projects:
        brief = p.brief
        script = p.script
        versions = script.versions if script else []
        current_ver = None
        if script and versions:
            current_ver = next((v for v in versions if v.id == script.current_version_id), versions[0])
        word_count = 0
        sections_count = 0
        if current_ver:
            secs = current_ver.structured_sections_json or []
            sections_count = len(secs)
            word_count = count_words(" ".join((s.get("narration_text") or "") for s in secs))
        results.append(
            ProjectListItem(
                id=p.id,
                title=p.title,
                project_type=p.project_type,
                status=p.status,
                description=p.description,
                platform=p.platform,
                aspect_ratio=p.aspect_ratio,
                target_duration_sec=p.target_duration_sec,
                language=p.language,
                audio_mode=getattr(p, "audio_mode", "NARRATION") or "NARRATION",
                created_at=p.created_at,
                updated_at=p.updated_at,
                topic=brief.topic if brief else "",
                category=brief.category if brief else "",
                content_mode=brief.content_mode if brief else "KNOWLEDGE_BASED",
                script_approval_status=script.approval_status if script else "DRAFT",
                script_versions_count=len(versions),
                word_count=word_count,
                sections_count=sections_count,
            )
        )
    return results


def create_project(db: Session, payload: ProjectCreate) -> Project:
    project = Project(
        title=payload.title.strip(),
        project_type=payload.project_type.value,
        status=ProjectStatus.DRAFT.value,
        description=payload.description,
        platform=payload.platform.value,
        aspect_ratio=payload.aspect_ratio,
        target_duration_sec=payload.target_duration_sec,
        language=payload.language,
        audio_mode=payload.audio_mode.value,
    )
    db.add(project)
    db.flush()

    brief_in = payload.brief
    brief = CreativeBrief(
        project_id=project.id,
        topic=(brief_in.topic if brief_in and brief_in.topic.strip() else payload.title.strip()),
        category=brief_in.category if brief_in else "Công nghệ & Khoa học",
        target_audience=brief_in.target_audience if brief_in else "Người xem phổ thông",
        tone=brief_in.tone if brief_in else "Chuyên nghiệp, dễ hiểu",
        content_mode=brief_in.content_mode.value if brief_in else "KNOWLEDGE_BASED",
        narration_style=brief_in.narration_style if brief_in else "Kể chuyện trực quan",
        visual_style=brief_in.visual_style if brief_in else "Tài liệu hiện đại",
        additional_instructions=brief_in.additional_instructions if brief_in else None,
    )
    db.add(brief)

    script = Script(
        project_id=project.id,
        approval_status=ScriptApprovalStatus.DRAFT.value,
    )
    db.add(script)
    db.commit()

    ensure_project_storage(project.id)
    loaded = get_project_or_404(db, project.id)
    assert loaded is not None
    return loaded


def update_project(db: Session, project: Project, payload: ProjectUpdate) -> Project:
    if payload.status is not None and payload.status.value != project.status:
        validate_project_transition(project.status, payload.status.value)
        project.status = payload.status.value

    if payload.title is not None:
        project.title = payload.title.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.platform is not None:
        project.platform = payload.platform.value
    if payload.aspect_ratio is not None:
        project.aspect_ratio = payload.aspect_ratio
    if payload.target_duration_sec is not None:
        project.target_duration_sec = payload.target_duration_sec
    if payload.language is not None:
        project.language = payload.language
    if payload.audio_mode is not None:
        project.audio_mode = payload.audio_mode.value

    if payload.brief is not None:
        brief = project.brief
        if brief is None:
            brief = CreativeBrief(project_id=project.id)
            db.add(brief)
        brief.topic = payload.brief.topic
        brief.category = payload.brief.category
        brief.target_audience = payload.brief.target_audience
        brief.tone = payload.brief.tone
        brief.content_mode = payload.brief.content_mode.value
        brief.narration_style = payload.brief.narration_style
        brief.visual_style = payload.brief.visual_style
        brief.additional_instructions = payload.brief.additional_instructions
        brief.updated_at = _utcnow()

    project.updated_at = _utcnow()
    db.commit()
    loaded = get_project_or_404(db, project.id)
    assert loaded is not None
    return loaded


def soft_delete_project(db: Session, project: Project) -> None:
    project.is_deleted = True
    project.updated_at = _utcnow()
    db.commit()


def serialize_project_detail(project: Project) -> ProjectDetailResponse:
    script = project.script
    current_version_no: int | None = None
    if script and script.versions:
        cur = next((v for v in script.versions if v.id == script.current_version_id), script.versions[0])
        current_version_no = cur.version_no

    recent_jobs = [
        {
            "id": j.id,
            "job_type": j.job_type,
            "provider": j.provider,
            "model": j.model,
            "status": j.status,
            "progress": j.progress,
            "error_code": j.error_code,
            "error_message": j.error_message,
            "actual_usage_json": j.actual_usage_json,
            "created_at": j.created_at,
            "completed_at": j.completed_at,
        }
        for j in (project.jobs or [])[:10]
    ]

    return ProjectDetailResponse(
        id=project.id,
        title=project.title,
        project_type=project.project_type,
        status=project.status,
        description=project.description,
        platform=project.platform,
        aspect_ratio=project.aspect_ratio,
        target_duration_sec=project.target_duration_sec,
        language=project.language,
        audio_mode=getattr(project, "audio_mode", "NARRATION") or "NARRATION",
        created_at=project.created_at,
        updated_at=project.updated_at,
        brief=project.brief,
        sources=project.sources,
        script_approval_status=script.approval_status if script else "DRAFT",
        current_version_no=current_version_no,
        approvals=project.approvals,
        recent_jobs=recent_jobs,
    )


def add_research_source(db: Session, project: Project, payload: ResearchSourceCreate) -> ResearchSource:
    source = ResearchSource(
        project_id=project.id,
        title=payload.title.strip(),
        url=payload.url.strip() if payload.url else None,
        publisher=payload.publisher.strip() if payload.publisher else None,
        excerpt=payload.excerpt.strip() if payload.excerpt else None,
        source_type=payload.source_type.value,
        verification_status=payload.verification_status.value,
    )
    db.add(source)
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(source)
    return source


def delete_research_source(db: Session, project: Project, source_id: str) -> bool:
    source = (
        db.query(ResearchSource)
        .filter(ResearchSource.id == source_id, ResearchSource.project_id == project.id)
        .first()
    )
    if not source:
        return False
    db.delete(source)
    project.updated_at = _utcnow()
    db.commit()
    return True


def _ensure_script(db: Session, project: Project) -> Script:
    if project.script is not None:
        return project.script
    script = Script(project_id=project.id, approval_status=ScriptApprovalStatus.DRAFT.value)
    db.add(script)
    db.flush()
    project.script = script
    return script


def _next_version_no(script: Script) -> int:
    if not script.versions:
        return 1
    return max(v.version_no for v in script.versions) + 1


def generate_knowledge_script(
    db: Session,
    project: Project,
    provider: TextGenerationProvider,
    payload: GenerateScriptRequest,
) -> GenerateScriptResponse:
    brief = project.brief
    if brief is None:
        brief = CreativeBrief(project_id=project.id, topic=project.title)
        db.add(brief)
        db.flush()

    if not (brief.topic or "").strip():
        raise ProviderError(
            code="VALIDATION_ERROR",
            message="Vui lòng nhập chủ đề trước khi yêu cầu AI tạo kịch bản.",
            status_code=422,
        )

    script = _ensure_script(db, project)
    previous_status = project.status

    job = GenerationJob(
        project_id=project.id,
        job_type="KNOWLEDGE_SCRIPT_GENERATION",
        provider=provider.capabilities.provider_key,
        model=payload.model_override,
        input_json={
            "topic": brief.topic,
            "platform": project.platform,
            "aspect_ratio": project.aspect_ratio,
            "target_duration_sec": project.target_duration_sec,
            "content_mode": brief.content_mode,
            "custom_instruction": payload.custom_instruction,
            "sources_count": len(project.sources),
        },
        status=JobStatus.RUNNING.value,
        progress=15,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="STARTED",
            message=f"Bắt đầu tạo kịch bản kiến thức cho chủ đề: {brief.topic[:120]}",
        )
    )

    if project.status in (ProjectStatus.DRAFT.value, ProjectStatus.SCRIPT_REVIEW.value, ProjectStatus.FAILED.value):
        project.status = ProjectStatus.RESEARCHING.value
    db.commit()

    prompt = build_knowledge_script_prompt(
        project=project,
        brief=brief,
        sources=project.sources,
        custom_instruction=payload.custom_instruction,
    )

    try:
        result = provider.generate_structured(
            system_instruction=SYSTEM_INSTRUCTION_KNOWLEDGE,
            prompt=prompt,
            response_schema=StructuredKnowledgeScriptOutput,
            model=payload.model_override,
            temperature=0.7,
        )
    except ProviderError as err:
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = err.code
        job.error_message = err.message
        job.completed_at = _utcnow()
        db.add(
            JobEvent(
                job_id=job.id,
                event_type="FAILED",
                message=err.message,
                payload_json={"code": err.code, "retryable": err.retryable},
            )
        )
        project.status = previous_status if previous_status != ProjectStatus.RESEARCHING.value else ProjectStatus.DRAFT.value
        db.commit()
        raise

    structured = result.data
    sections_dicts = [sec.model_dump() for sec in structured.narration_sections]
    brief_dict = structured.content_brief.model_dump()
    brief_dict["suggested_title"] = structured.suggested_title
    brief_dict["grounding_limitation_note"] = structured.grounding_limitation_note
    brief_dict["research_notes"] = [n.model_dump() for n in structured.research_notes]
    warnings_dicts = [w.model_dump() for w in structured.fact_check_warnings]

    version_no = _next_version_no(script)
    version = ScriptVersion(
        script_id=script.id,
        version_no=version_no,
        title=structured.suggested_title or project.title,
        content_brief_json=brief_dict,
        structured_sections_json=sections_dicts,
        full_text=compose_full_text(sections_dicts),
        fact_check_warnings_json=warnings_dicts,
        generation_metadata_json={
            "provider": result.provider,
            "model": result.model,
            "job_id": job.id,
            "usage": result.usage.to_dict(),
            "generated_at_utc": _utcnow().isoformat(),
            "content_mode": brief.content_mode,
        },
        change_summary=f"AI tạo kịch bản v{version_no} ({result.model})",
    )
    db.add(version)
    db.flush()

    script.current_version_id = version.id
    script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
    script.updated_at = _utcnow()

    project.status = ProjectStatus.SCRIPT_REVIEW.value
    project.updated_at = _utcnow()

    job.model = result.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = result.usage.to_dict()
    job.output_json = {"script_version_id": version.id, "version_no": version.version_no}
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Đã tạo thành công kịch bản phiên bản v{version_no} ({len(sections_dicts)} phân đoạn).",
            payload_json={"model": result.model, "total_tokens": result.usage.total_tokens},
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
    reloaded = _reload_project(db, project.id)
    assert reloaded.script is not None
    return GenerateScriptResponse(
        script=serialize_script(reloaded.script),
        job_id=job.id,
        provider=result.provider,
        model=result.model,
        usage=result.usage.to_dict(),
        project_status=reloaded.status,
    )


def save_script_edits(
    db: Session,
    project: Project,
    payload: ScriptUpdateRequest,
) -> ScriptResponse:
    script = _ensure_script(db, project)
    sections_dicts = [s.model_dump() for s in payload.sections]
    full_text = compose_full_text(sections_dicts)

    current = (
        db.query(ScriptVersion).filter(ScriptVersion.id == script.current_version_id).first()
        if script.current_version_id
        else None
    )

    if current is None or payload.create_new_version:
        version_no = _next_version_no(script)
        base_brief = payload.content_brief if payload.content_brief is not None else (
            current.content_brief_json if current else {}
        )
        base_warnings = payload.fact_check_warnings if payload.fact_check_warnings is not None else (
            current.fact_check_warnings_json if current else []
        )
        new_ver = ScriptVersion(
            script_id=script.id,
            version_no=version_no,
            title=payload.title or (current.title if current else project.title),
            content_brief_json=base_brief,
            structured_sections_json=sections_dicts,
            full_text=full_text,
            fact_check_warnings_json=base_warnings,
            generation_metadata_json={
                "source": "MANUAL_EDIT",
                "edited_at_utc": _utcnow().isoformat(),
            },
            change_summary=payload.change_summary or f"Lưu phiên bản chỉnh sửa v{version_no}",
        )
        db.add(new_ver)
        db.flush()
        script.current_version_id = new_ver.id
    else:
        if payload.title is not None:
            current.title = payload.title
        if payload.content_brief is not None:
            current.content_brief_json = payload.content_brief
        current.structured_sections_json = sections_dicts
        current.full_text = full_text
        if payload.fact_check_warnings is not None:
            current.fact_check_warnings_json = payload.fact_check_warnings
        if payload.change_summary:
            current.change_summary = payload.change_summary

    if script.approval_status == ScriptApprovalStatus.APPROVED.value:
        script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
        if project.status == ProjectStatus.SCRIPT_APPROVED.value:
            project.status = ProjectStatus.SCRIPT_REVIEW.value
    elif project.status == ProjectStatus.DRAFT.value and sections_dicts:
        script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
        project.status = ProjectStatus.SCRIPT_REVIEW.value

    script.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()

    reloaded = _reload_project(db, project.id)
    assert reloaded.script is not None
    return serialize_script(reloaded.script)


def create_script_version_snapshot(
    db: Session,
    project: Project,
    payload: CreateVersionRequest,
) -> ScriptResponse:
    script = _ensure_script(db, project)
    current = (
        db.query(ScriptVersion).filter(ScriptVersion.id == script.current_version_id).first()
        if script.current_version_id
        else None
    )
    sections_dicts = (
        [s.model_dump() for s in payload.sections]
        if payload.sections is not None
        else (list(current.structured_sections_json) if current else [])
    )
    version_no = _next_version_no(script)
    new_ver = ScriptVersion(
        script_id=script.id,
        version_no=version_no,
        title=payload.title or (current.title if current else project.title),
        content_brief_json=payload.content_brief
        if payload.content_brief is not None
        else (dict(current.content_brief_json) if current else {}),
        structured_sections_json=sections_dicts,
        full_text=compose_full_text(sections_dicts),
        fact_check_warnings_json=payload.fact_check_warnings
        if payload.fact_check_warnings is not None
        else (list(current.fact_check_warnings_json) if current else []),
        generation_metadata_json={
            "source": "MANUAL_SNAPSHOT",
            "saved_at_utc": _utcnow().isoformat(),
        },
        change_summary=payload.change_summary,
    )
    db.add(new_ver)
    db.flush()
    script.current_version_id = new_ver.id
    if script.approval_status == ScriptApprovalStatus.APPROVED.value:
        script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
        if project.status == ProjectStatus.SCRIPT_APPROVED.value:
            project.status = ProjectStatus.SCRIPT_REVIEW.value
    elif project.status == ProjectStatus.DRAFT.value and sections_dicts:
        script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
        project.status = ProjectStatus.SCRIPT_REVIEW.value

    script.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()

    reloaded = _reload_project(db, project.id)
    assert reloaded.script is not None
    return serialize_script(reloaded.script)


def rewrite_script_section(
    db: Session,
    project: Project,
    provider: TextGenerationProvider,
    payload: RewriteSectionRequest,
) -> RewriteSectionResponse:
    script = _ensure_script(db, project)
    current = (
        db.query(ScriptVersion).filter(ScriptVersion.id == script.current_version_id).first()
        if script.current_version_id
        else None
    )
    if current is None or not current.structured_sections_json:
        raise ProviderError(
            code="NO_SCRIPT_CONTENT",
            message="Dự án chưa có phân đoạn kịch bản nào để biên tập lại.",
            status_code=400,
        )

    sections = [dict(s) for s in current.structured_sections_json]
    target_idx: int | None = None
    if payload.section_id:
        for i, sec in enumerate(sections):
            if sec.get("section_id") == payload.section_id:
                target_idx = i
                break
    elif payload.action == "REGENERATE_HOOK":
        target_idx = 0
    elif payload.action == "REGENERATE_ENDING":
        target_idx = len(sections) - 1

    if target_idx is None:
        raise ProviderError(
            code="SECTION_NOT_FOUND",
            message="Không tìm thấy phân đoạn kịch bản cần biên tập.",
            status_code=404,
        )

    brief = project.brief or CreativeBrief(project_id=project.id, topic=project.title)
    target_sec = sections[target_idx]

    job = GenerationJob(
        project_id=project.id,
        job_type=f"SCRIPT_SECTION_{payload.action}",
        provider=provider.capabilities.provider_key,
        model=payload.model_override,
        input_json={
            "section_id": target_sec.get("section_id"),
            "action": payload.action,
            "instruction": payload.instruction,
        },
        status=JobStatus.RUNNING.value,
        progress=20,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.commit()

    prompt = build_section_rewrite_prompt(
        project=project,
        brief=brief,
        target_section=target_sec,
        all_sections=sections,
        action=payload.action,
        instruction=payload.instruction,
    )

    try:
        result = provider.generate_structured(
            system_instruction=SYSTEM_INSTRUCTION_KNOWLEDGE,
            prompt=prompt,
            response_schema=SectionRewriteOutput,
            model=payload.model_override,
            temperature=0.75,
        )
    except ProviderError as err:
        job.status = JobStatus.FAILED.value
        job.progress = 100
        job.error_code = err.code
        job.error_message = err.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=err.message))
        db.commit()
        raise

    rewritten = result.data
    updated_sec = dict(target_sec)
    updated_sec["label"] = rewritten.label or target_sec.get("label", "")
    updated_sec["time_range"] = rewritten.time_range or target_sec.get("time_range", "")
    updated_sec["narration_text"] = rewritten.narration_text
    updated_sec["visual_suggestion"] = rewritten.visual_suggestion
    sections[target_idx] = updated_sec

    new_brief = dict(current.content_brief_json or {})
    if payload.action == "REGENERATE_HOOK":
        new_brief["hook"] = rewritten.narration_text
    elif payload.action == "REGENERATE_ENDING":
        new_brief["cta"] = rewritten.narration_text

    version_no = _next_version_no(script)
    new_ver = ScriptVersion(
        script_id=script.id,
        version_no=version_no,
        title=current.title,
        content_brief_json=new_brief,
        structured_sections_json=sections,
        full_text=compose_full_text(sections),
        fact_check_warnings_json=list(current.fact_check_warnings_json or []),
        generation_metadata_json={
            "provider": result.provider,
            "model": result.model,
            "job_id": job.id,
            "action": payload.action,
            "target_section_id": updated_sec.get("section_id"),
            "usage": result.usage.to_dict(),
            "generated_at_utc": _utcnow().isoformat(),
        },
        change_summary=f"AI {payload.action} phân đoạn '{updated_sec.get('label')}' (v{version_no})",
    )
    db.add(new_ver)
    db.flush()

    script.current_version_id = new_ver.id
    script.approval_status = ScriptApprovalStatus.IN_REVIEW.value
    script.updated_at = _utcnow()
    project.status = ProjectStatus.SCRIPT_REVIEW.value
    project.updated_at = _utcnow()

    job.model = result.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = result.usage.to_dict()
    job.output_json = {
        "script_version_id": new_ver.id,
        "version_no": version_no,
        "change_note": rewritten.change_note,
    }
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Đã biên tập lại phân đoạn '{updated_sec.get('label')}' → v{version_no}.",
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

    reloaded = _reload_project(db, project.id)
    assert reloaded.script is not None
    return RewriteSectionResponse(
        script=serialize_script(reloaded.script),
        updated_section_id=str(updated_sec.get("section_id")),
        change_note=rewritten.change_note,
        job_id=job.id,
        provider=result.provider,
        model=result.model,
        usage=result.usage.to_dict(),
    )


def approve_project_script(
    db: Session,
    project: Project,
    payload: ApproveScriptRequest,
) -> tuple[ScriptResponse, Approval]:
    script = _ensure_script(db, project)
    current = (
        db.query(ScriptVersion).filter(ScriptVersion.id == script.current_version_id).first()
        if script.current_version_id
        else None
    )
    if current is None or not (current.structured_sections_json or current.full_text.strip()):
        raise ValueError("Chưa có nội dung kịch bản để duyệt. Hãy tạo hoặc soạn ít nhất một phân đoạn.")

    if project.status == ProjectStatus.DRAFT.value:
        validate_project_transition(project.status, ProjectStatus.SCRIPT_REVIEW.value)
        project.status = ProjectStatus.SCRIPT_REVIEW.value

    validate_project_transition(project.status, ProjectStatus.SCRIPT_APPROVED.value)
    project.status = ProjectStatus.SCRIPT_APPROVED.value
    script.approval_status = ScriptApprovalStatus.APPROVED.value
    script.updated_at = _utcnow()
    project.updated_at = _utcnow()

    approval = Approval(
        project_id=project.id,
        target_type=ApprovalTargetType.SCRIPT.value,
        target_id=current.id,
        state=ApprovalState.APPROVED.value,
        user_note=payload.user_note,
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)

    reloaded = _reload_project(db, project.id)
    assert reloaded.script is not None
    return serialize_script(reloaded.script), approval
