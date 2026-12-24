from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session, selectinload

from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    CreativeTechnique,
    Project,
    ProjectBible,
    ReferenceVideo,
    Scene,
    StyleBlueprint,
    StyleCollection,
    VideoAnalysis,
)
from app.schemas.filmmaking import (
    ReusableLibraryItemCreateRequest,
    ReusableLibraryItemResponse,
    ShotBreakdownItem,
    ShotPlanSpec,
    StyleBlueprintApproveRequest,
    StyleBlueprintCreateRequest,
    StyleBlueprintResponse,
    StyleBlueprintSpec,
    StyleBlueprintUpdateRequest,
    VideoMdResponse,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_ts(ms: int | None) -> str:
    if ms is None or ms < 0:
        return "00:00.0"
    sec = ms / 1000.0
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:04.1f}"


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


# ==================== 1. Reference Intelligence — VIDEO.md ====================


def _infer_origin_hypothesis(visual_summary: str, editing_tech: str, camera_move: str) -> str:
    blob = f"{visual_summary} {editing_tech} {camera_move}".lower()
    if any(k in blob for k in ("3d", "remotion", "motion graphics", "vector", "hoạt hình", "kinetic", "svg", "cgi")):
        return "CODED_MOTION"
    if any(k in blob for k in ("ai generated", "veo", "kling", "sora", "runway", "morph", "ai-generated")):
        return "AI_GENERATED"
    if any(k in blob for k in ("quay thực", "camera cầm tay", "handheld", "interview", "vlog", "filmed", "live action")):
        return "FILMED"
    return "UNKNOWN"


def generate_video_md(db: Session, reference_id: str) -> VideoMdResponse:
    """Build an honest, evidence-backed VIDEO.md & shot-by-shot breakdown from an analyzed ReferenceVideo."""
    ref = (
        db.query(ReferenceVideo)
        .options(
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.segments),
            selectinload(ReferenceVideo.analyses).selectinload(VideoAnalysis.insights),
            selectinload(ReferenceVideo.keyframes),
            selectinload(ReferenceVideo.transcript),
        )
        .filter(ReferenceVideo.id == reference_id)
        .first()
    )
    if not ref:
        raise LookupError("Không tìm thấy video tham khảo yêu cầu.")

    latest_analysis = next((a for a in ref.analyses if a.status == "SUCCEEDED"), None) or (
        ref.analyses[0] if ref.analyses else None
    )
    if not latest_analysis:
        raise ValueError(
            "Video tham khảo này chưa có bản phân tích nào. Hãy chạy phân tích trong Phòng lab phân tích video trước."
        )

    report = latest_analysis.report_json or {}
    shots: list[ShotBreakdownItem] = []

    if latest_analysis.segments:
        for idx, seg in enumerate(latest_analysis.segments, start=1):
            ev = seg.evidence_json or {}
            start_s = round(seg.start_ms / 1000.0, 2)
            end_s = round(seg.end_ms / 1000.0, 2)
            shots.append(
                ShotBreakdownItem(
                    shot_index=idx,
                    start_sec=start_s,
                    end_sec=end_s,
                    timestamp_label=f"{_fmt_ts(seg.start_ms)} – {_fmt_ts(seg.end_ms)}",
                    origin_hypothesis=_infer_origin_hypothesis(
                        seg.visual_summary, seg.editing_technique, seg.camera_movement
                    ),  # type: ignore[arg-type]
                    composition=str(ev.get("composition") or seg.visual_summary or "Chưa đủ dữ liệu từ nguồn"),
                    subject=str(ev.get("subject") or seg.title or "Chưa đủ dữ liệu từ nguồn"),
                    camera_angle=seg.camera_angle or "Chưa đủ dữ liệu từ nguồn",
                    camera_movement=seg.camera_movement or "Chưa đủ dữ liệu từ nguồn",
                    lighting=str(ev.get("lighting") or report.get("visual_analysis", {}).get("lighting") or "Chưa đủ dữ liệu từ nguồn"),
                    color=str(ev.get("color") or report.get("visual_analysis", {}).get("color_palette") or "Chưa đủ dữ liệu từ nguồn"),
                    motion=str(ev.get("motion") or seg.camera_movement or "Chưa đủ dữ liệu từ nguồn"),
                    editing=seg.editing_technique or "Chưa đủ dữ liệu từ nguồn",
                    sound=seg.audio_notes or "Chưa đủ dữ liệu từ nguồn",
                    creative_technique=seg.creative_lesson or "Chưa đủ dữ liệu từ nguồn",
                    evidence_confidence=seg.confidence or "OBSERVED",
                )
            )
    elif ref.keyframes:
        # Honest fallback: only report extracted keyframes without inventing camera/lighting facts
        dur_ms = ref.duration_ms or 0
        for idx, kf in enumerate(ref.keyframes, start=1):
            next_ms = ref.keyframes[idx].timestamp_ms if idx < len(ref.keyframes) else max(kf.timestamp_ms + 1000, dur_ms)
            shots.append(
                ShotBreakdownItem(
                    shot_index=idx,
                    start_sec=round(kf.timestamp_ms / 1000.0, 2),
                    end_sec=round(next_ms / 1000.0, 2),
                    timestamp_label=f"{_fmt_ts(kf.timestamp_ms)} – {_fmt_ts(next_ms)}",
                    origin_hypothesis="UNKNOWN",
                    composition="Chỉ có keyframe FFmpeg — chưa có phân tích bố cục chi tiết từ AI.",
                    subject="Chưa đủ dữ liệu từ nguồn",
                    camera_angle="Chưa đủ dữ liệu từ nguồn",
                    camera_movement="Chưa đủ dữ liệu từ nguồn",
                    lighting="Chưa đủ dữ liệu từ nguồn",
                    color="Chưa đủ dữ liệu từ nguồn",
                    motion="Chưa đủ dữ liệu từ nguồn",
                    editing=f"Điểm cắt cảnh FFmpeg (scene_score={kf.scene_score or 0:.2f})",
                    sound="Chưa đủ dữ liệu từ nguồn",
                    creative_technique="Chưa đủ dữ liệu từ nguồn",
                    evidence_confidence="OBSERVED_KEYFRAME_ONLY",
                )
            )

    res_label = f"{ref.width}×{ref.height}" if (ref.width and ref.height) else "Chưa xác định (chưa có tệp video cục bộ)"
    fps_label = f"{ref.fps:.2f} fps" if ref.fps else "Chưa xác định"
    dur_label = f"{ref.duration_ms / 1000.0:.2f}s" if ref.duration_ms else "Chưa xác định"
    overview = (
        report.get("executive_summary")
        or report.get("overview")
        or "Báo cáo tổng hợp dựa trên các minh chứng đã trích xuất được từ video tham khảo."
    )

    evidence_warning = (
        "Mọi mục ghi 'Chưa đủ dữ liệu từ nguồn' thể hiện tệp video/transcript hiện tại chưa cung cấp "
        "đủ bằng chứng để kết luận; hệ thống không tự suy diễn thông số kỹ thuật."
    )

    lines: list[str] = [
        f"# VIDEO.md — {ref.title}",
        "",
        "## 1. Tổng quan video (Video Overview)",
        f"- **Mã tham khảo:** `{ref.id}`",
        f"- **Nguồn:** `{ref.source_type}` {f'({ref.source_url})' if ref.source_url else '(Tệp tải lên cục bộ)'}",
        f"- **Độ phân giải / FPS / Thời lượng:** {res_label} · {fps_label} · {dur_label}",
        f"- **Số keyframe FFmpeg:** {len(ref.keyframes)} · **Có transcript:** {'Có' if (ref.transcript and ref.transcript.full_text.strip()) else 'Không'}",
        f"- **Mức tin cậy tổng thể:** `{latest_analysis.overall_confidence_label}`",
        f"- **Tóm tắt:** {overview}",
        "",
        f"> **Lưu ý minh chứng:** {evidence_warning}",
        "",
        "## 2. Phân rã từng cú máy (Shot-by-Shot Breakdown)",
        "",
    ]

    if not shots:
        lines.append("_Chưa có dữ liệu phân đoạn hoặc keyframe để phân rã từng cú máy._")
    else:
        for s in shots:
            lines.extend(
                [
                    f"### Shot #{s.shot_index:02d} — `{s.timestamp_label}` (`{s.origin_hypothesis}` · `{s.evidence_confidence}`)",
                    f"- **Chủ thể (Subject):** {s.subject}",
                    f"- **Bố cục (Composition):** {s.composition}",
                    f"- **Góc máy (Camera Angle):** {s.camera_angle}",
                    f"- **Chuyển động máy (Camera Movement):** {s.camera_movement}",
                    f"- **Ánh sáng (Lighting):** {s.lighting}",
                    f"- **Màu sắc (Color):** {s.color}",
                    f"- **Chuyển động chủ thể/khung hình (Motion):** {s.motion}",
                    f"- **Kỹ thuật dựng (Editing):** {s.editing}",
                    f"- **Âm thanh (Sound):** {s.sound}",
                    f"- **Kỹ thuật sáng tạo rút ra (Creative Technique):** {s.creative_technique}",
                    "",
                ]
            )

    lines.append("## 3. Bài học sáng tạo đã trích xuất (Creative Techniques)")
    if latest_analysis.insights:
        for ins in latest_analysis.insights:
            ts_part = f" (`{_fmt_ts(ins.start_ms)}–{_fmt_ts(ins.end_ms)}`)" if ins.start_ms is not None else ""
            lines.append(f"- **[{ins.category}] {ins.title}**{ts_part}: {ins.lesson} *(Độ tin cậy: `{ins.insight_type}`)*")
    else:
        lines.append("- _Chưa có bài học sáng tạo nào được trích xuất._")

    md_content = "\n".join(lines)
    latest_analysis.video_md_content = md_content
    latest_analysis.shot_breakdown_json = [s.model_dump() for s in shots]
    db.commit()

    return VideoMdResponse(
        reference_id=ref.id,
        analysis_id=latest_analysis.id,
        reference_title=ref.title,
        shot_count=len(shots),
        shots=shots,
        markdown_content=md_content,
        evidence_warning=evidence_warning,
    )


# ==================== 2. Creative Memory — STYLE_BLUEPRINT.md ====================


def render_style_blueprint_markdown(title: str, spec: StyleBlueprintSpec, source_ref_ids: list[str]) -> str:
    palette_str = ", ".join(f"`{c}`" for c in spec.color_palette) if spec.color_palette else "_Chưa chỉ định_"
    src_str = ", ".join(f"`{rid}`" for rid in source_ref_ids) if source_ref_ids else "_Tạo thủ công / tổng hợp từ Bộ phong cách_"
    return "\n".join(
        [
            f"# STYLE_BLUEPRINT.md — {title}",
            "",
            f"> **Nguồn tham khảo tổng hợp:** {src_str}",
            f"> **Nguyên tắc bản quyền:** {spec.non_copying_guardrail}",
            "",
            "## 1. Chỉ đạo nghệ thuật (Art Direction)",
            spec.art_direction or "_Chưa cập nhật_",
            "",
            "## 2. Nhận diện hình ảnh (Visual Identity)",
            spec.visual_identity or "_Chưa cập nhật_",
            "",
            "## 3. Bảng màu chủ đạo (Color Palette)",
            palette_str,
            "",
            "## 4. Ánh sáng & không khí (Lighting)",
            spec.lighting or "_Chưa cập nhật_",
            "",
            "## 5. Nguyên tắc thiết kế nhân vật (Character Design Principles)",
            spec.character_design_principles or "_Chưa cập nhật_",
            "",
            "## 6. Phong cách bối cảnh 3D / không gian (Environment Style)",
            spec.environment_style or "_Chưa cập nhật_",
            "",
            "## 7. Ngôn ngữ máy quay (Camera Language)",
            spec.camera_language or "_Chưa cập nhật_",
            "",
            "## 8. Phong cách chuyển động (Movement Style)",
            spec.movement_style or "_Chưa cập nhật_",
            "",
            "## 9. Nhịp dựng (Editing Pace)",
            spec.editing_pace or "_Chưa cập nhật_",
            "",
            "## 10. Typography & Phụ đề (Typography)",
            spec.typography or "_Chưa cập nhật_",
            "",
            "## 11. Thiết kế âm thanh (Sound Design)",
            spec.sound_design or "_Chưa cập nhật_",
            "",
            "## 12. Kỹ thuật chuyển cảnh (Transition Techniques)",
            spec.transition_techniques or "_Chưa cập nhật_",
            "",
        ]
    )


def _serialize_blueprint(row: StyleBlueprint) -> StyleBlueprintResponse:
    spec = StyleBlueprintSpec.model_validate(row.blueprint_json or {})
    return StyleBlueprintResponse(
        id=row.id,
        collection_id=row.collection_id,
        title=row.title,
        version_no=row.version_no,
        approval_status=row.approval_status,
        blueprint=spec,
        markdown_content=row.markdown_content or render_style_blueprint_markdown(row.title, spec, row.source_reference_ids_json or []),
        versions_history=row.versions_history_json or [],
        source_reference_ids=row.source_reference_ids_json or [],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def list_style_blueprints(db: Session, collection_id: str | None = None) -> list[StyleBlueprintResponse]:
    q = db.query(StyleBlueprint)
    if collection_id:
        q = q.filter(StyleBlueprint.collection_id == collection_id)
    rows = q.order_by(StyleBlueprint.updated_at.desc()).all()
    return [_serialize_blueprint(r) for r in rows]


def get_style_blueprint(db: Session, blueprint_id: str) -> StyleBlueprintResponse:
    row = db.query(StyleBlueprint).filter(StyleBlueprint.id == blueprint_id).first()
    if not row:
        raise LookupError("Không tìm thấy Style Blueprint yêu cầu.")
    return _serialize_blueprint(row)


def create_style_blueprint(db: Session, payload: StyleBlueprintCreateRequest) -> StyleBlueprintResponse:
    source_ids = list(dict.fromkeys(payload.source_reference_ids or []))
    techniques: list[CreativeTechnique] = []
    collection_name = payload.title

    if payload.collection_id:
        col = db.query(StyleCollection).filter(StyleCollection.id == payload.collection_id).first()
        if not col:
            raise LookupError("Không tìm thấy Bộ phong cách (Style Collection) đã chọn.")
        collection_name = col.name
        for link in col.technique_links:
            if link.technique:
                techniques.append(link.technique)
                if link.technique.source_reference_video_id:
                    source_ids.append(link.technique.source_reference_video_id)
        for src in col.sources:
            if src.reference_video_id:
                source_ids.append(src.reference_video_id)
        source_ids = list(dict.fromkeys(source_ids))

    if payload.blueprint is not None:
        spec = payload.blueprint
    else:
        # Synthesize structured blueprint from verified techniques in Creative Knowledge Base (RAG — no model fine-tuning!)
        by_cat: dict[str, list[str]] = {}
        for t in techniques:
            by_cat.setdefault(t.category, []).append(f"{t.title}: {t.summary}")

        def _join(cats: tuple[str, ...], fallback: str) -> str:
            items: list[str] = []
            for c in cats:
                items.extend(by_cat.get(c, []))
            return " | ".join(items[:3]) if items else fallback

        spec = StyleBlueprintSpec(
            art_direction=_join(
                ("VISUAL", "HOOK"),
                f"Chỉ đạo nghệ thuật hiện đại lấy cảm hứng từ {collection_name}: nhân vật hoạt hình 2D sắc nét trong không gian 3D có chiều sâu.",
            ),
            visual_identity="Nhân vật 2D đường viền gọn đặt trong môi trường 3D tô màu phong phú, phân tách rõ tiền cảnh – trung cảnh – hậu cảnh.",
            color_palette=["#101216", "#1B2028", "#8B7CFF", "#55B8C8", "#FFB86C", "#47C992"],
            lighting=_join(
                ("LIGHTING", "VISUAL"),
                "Ánh sáng khí quyển kết hợp đèn chính ấm và đèn viền cyan/violet cùng sương mù chiều sâu mềm.",
            ),
            character_design_principles="Tỷ lệ nhân vật nhất quán giữa mọi phân cảnh, biểu cảm rõ, trang phục tương phản nhẹ với bối cảnh 3D.",
            environment_style="Thành phố công nghệ/bối cảnh 3D được tạo hình theo lớp kiến trúc, chiều sâu parallax và hạt khí quyển nhẹ.",
            camera_language=_join(
                ("CAMERA",),
                "Ưu tiên cú máy dolly-in chậm, tracking ngang theo nhân vật và góc máy hơi thấp tạo cảm giác điện ảnh.",
            ),
            movement_style="Chuyển động nhân vật 2D mượt kết hợp lướt camera 3D có easing mềm, tránh rung giật.",
            editing_pace=_join(
                ("EDITING", "PACING"),
                "Nhịp dựng 4–6 giây mỗi cảnh cho video dọc 9:16, mở đầu bằng móc câu hình ảnh trong 2 giây đầu.",
            ),
            typography="Font Be Vietnam Pro chuẩn dấu tiếng Việt, phụ đề ngắn 1–3 từ/nhóm có từ khóa nổi bật ở vùng an toàn.",
            sound_design=_join(
                ("AUDIO",),
                "Giọng thuyết minh rõ ràng kết hợp nhạc nền tự động giảm âm lượng (audio ducking) và hiệu ứng chuyển cảnh nhẹ.",
            ),
            transition_techniques="Chuyển cảnh fade mượt, trượt ngang theo hướng camera và zoom-in đồng bộ nhịp câu chuyện.",
        )

    md = payload.markdown_override or render_style_blueprint_markdown(payload.title, spec, source_ids)
    now_iso = _utcnow().isoformat()
    row = StyleBlueprint(
        id=str(uuid.uuid4()),
        collection_id=payload.collection_id,
        title=payload.title.strip(),
        version_no=1,
        approval_status="DRAFT",
        blueprint_json=spec.model_dump(),
        markdown_content=md,
        versions_history_json=[
            {
                "version_no": 1,
                "change_note": "Khởi tạo Style Blueprint",
                "created_at": now_iso,
                "blueprint": spec.model_dump(),
                "markdown_content": md,
            }
        ],
        source_reference_ids_json=source_ids,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_blueprint(row)


def update_style_blueprint(
    db: Session, blueprint_id: str, payload: StyleBlueprintUpdateRequest
) -> StyleBlueprintResponse:
    row = db.query(StyleBlueprint).filter(StyleBlueprint.id == blueprint_id).first()
    if not row:
        raise LookupError("Không tìm thấy Style Blueprint yêu cầu.")

    history = list(row.versions_history_json or [])

    if payload.restore_version_no is not None:
        match = next((h for h in history if h.get("version_no") == payload.restore_version_no), None)
        if not match:
            raise ValueError(f"Không tìm thấy phiên bản v{payload.restore_version_no} để khôi phục.")
        next_ver = row.version_no + 1
        row.version_no = next_ver
        row.blueprint_json = match.get("blueprint", row.blueprint_json)
        row.markdown_content = match.get("markdown_content", row.markdown_content)
        row.approval_status = "DRAFT"
        history.append(
            {
                "version_no": next_ver,
                "change_note": f"Khôi phục từ phiên bản v{payload.restore_version_no}",
                "created_at": _utcnow().isoformat(),
                "blueprint": row.blueprint_json,
                "markdown_content": row.markdown_content,
            }
        )
        row.versions_history_json = history[-25:]
        db.commit()
        db.refresh(row)
        return _serialize_blueprint(row)

    if payload.title is not None and payload.title.strip():
        row.title = payload.title.strip()

    spec = StyleBlueprintSpec.model_validate(row.blueprint_json or {})
    if payload.blueprint is not None:
        spec = payload.blueprint
        row.blueprint_json = spec.model_dump()

    if payload.markdown_content is not None:
        row.markdown_content = payload.markdown_content
    elif payload.blueprint is not None:
        row.markdown_content = render_style_blueprint_markdown(
            row.title, spec, row.source_reference_ids_json or []
        )

    next_ver = row.version_no + 1
    row.version_no = next_ver
    row.approval_status = "DRAFT"
    history.append(
        {
            "version_no": next_ver,
            "change_note": payload.change_note or f"Cập nhật thủ công v{next_ver}",
            "created_at": _utcnow().isoformat(),
            "blueprint": row.blueprint_json,
            "markdown_content": row.markdown_content,
        }
    )
    row.versions_history_json = history[-25:]
    db.commit()
    db.refresh(row)
    return _serialize_blueprint(row)


def approve_style_blueprint(
    db: Session, blueprint_id: str, payload: StyleBlueprintApproveRequest
) -> StyleBlueprintResponse:
    row = db.query(StyleBlueprint).filter(StyleBlueprint.id == blueprint_id).first()
    if not row:
        raise LookupError("Không tìm thấy Style Blueprint yêu cầu.")
    row.approval_status = "APPROVED"
    history = list(row.versions_history_json or [])
    history.append(
        {
            "version_no": row.version_no,
            "change_note": payload.user_note or f"Phê duyệt STYLE_BLUEPRINT.md v{row.version_no}",
            "approved": True,
            "created_at": _utcnow().isoformat(),
            "blueprint": row.blueprint_json,
            "markdown_content": row.markdown_content,
        }
    )
    row.versions_history_json = history[-25:]
    db.commit()
    db.refresh(row)
    return _serialize_blueprint(row)


def retrieve_blueprint_context_for_director(db: Session, blueprint_id: str) -> dict[str, Any]:
    """Programmatic RAG retrieval of an approved or draft Style Blueprint (never fine-tuning)."""
    bp = get_style_blueprint(db, blueprint_id)
    return {
        "retrieval_method": "STRUCTURED_RAG_CREATIVE_MEMORY",
        "fine_tuned_model": False,
        "blueprint_id": bp.id,
        "title": bp.title,
        "version_no": bp.version_no,
        "approval_status": bp.approval_status,
        "structured_spec": bp.blueprint.model_dump(),
        "markdown_excerpt": bp.markdown_content[:3000],
    }


# ==================== 3. Shot Director & Reusable Character/Environment Library ====================


def update_scene_shot_plan(
    db: Session, project_id: str, scene_id: str, shot_plan: ShotPlanSpec
) -> dict[str, Any]:
    scene = (
        db.query(Scene)
        .filter(Scene.id == scene_id, Scene.project_id == project_id)
        .first()
    )
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh trong dự án này.")
    if scene.approval_status == "APPROVED":
        raise ValueError("Phân cảnh đã duyệt và đang khóa. Hãy mở khóa trước khi sửa kế hoạch góc máy.")

    scene.shot_type = shot_plan.shot_size
    scene.camera_angle = shot_plan.camera_angle
    scene.camera_movement = shot_plan.camera_movement
    scene.lighting = shot_plan.lighting_mood
    scene.shot_plan_json = shot_plan.model_dump()
    db.commit()
    db.refresh(scene)
    return {
        "scene_id": scene.id,
        "scene_order": scene.scene_order,
        "title": scene.title,
        "shot_plan": scene.shot_plan_json,
        "updated_at": scene.updated_at.isoformat(),
    }


def _serialize_library_item(b: ProjectBible) -> ReusableLibraryItemResponse:
    return ReusableLibraryItemResponse(
        id=b.id,
        project_id=b.project_id,
        bible_type=b.bible_type,
        name=b.name,
        description=b.description,
        is_reusable_library=bool(b.is_reusable_library),
        spec=b.spec_json or b.attributes_json or {},
        locked=bool(b.locked),
        reference_image_url=_asset_url(b.reference_asset_id),
        updated_at=b.updated_at,
    )


def create_reusable_library_item(
    db: Session, payload: ReusableLibraryItemCreateRequest
) -> ReusableLibraryItemResponse:
    proj = db.query(Project).filter(Project.id == payload.project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    item = ProjectBible(
        project_id=proj.id,
        bible_type=payload.bible_type,
        name=payload.name.strip(),
        description=payload.description.strip(),
        attributes_json=payload.spec,
        spec_json=payload.spec,
        is_reusable_library=payload.is_reusable_library,
        locked=payload.locked,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize_library_item(item)


def list_reusable_library(
    db: Session, bible_type: str | None = None
) -> list[ReusableLibraryItemResponse]:
    q = db.query(ProjectBible).filter(ProjectBible.is_reusable_library.is_(True))
    if bible_type:
        q = q.filter(ProjectBible.bible_type == bible_type)
    rows = q.order_by(ProjectBible.updated_at.desc()).all()
    return [_serialize_library_item(r) for r in rows]


def clone_library_item_to_project(
    db: Session, target_project_id: str, library_item_id: str
) -> ReusableLibraryItemResponse:
    proj = db.query(Project).filter(Project.id == target_project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án đích.")
    src = db.query(ProjectBible).filter(ProjectBible.id == library_item_id).first()
    if not src:
        raise LookupError("Không tìm thấy mục thư viện nhân vật/bối cảnh.")

    cloned = ProjectBible(
        project_id=proj.id,
        bible_type=src.bible_type,
        name=src.name,
        description=src.description,
        attributes_json=dict(src.attributes_json or {}),
        spec_json=dict(src.spec_json or src.attributes_json or {}),
        reference_asset_id=src.reference_asset_id,
        is_reusable_library=False,
        locked=True,
    )
    db.add(cloned)
    db.commit()
    db.refresh(cloned)
    return _serialize_library_item(cloned)
