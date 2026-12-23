from __future__ import annotations

import hashlib
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from PIL import Image
from sqlalchemy.orm import Session, selectinload

from app.core.storage import (
    ensure_project_storage,
    ensure_storage_root,
    resolve_storage_path,
    sanitize_segment,
)
from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    Asset,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectBible,
    ProjectStatus,
    ProviderCapability,
    Scene,
    Script,
    Storyboard,
    StoryboardVersion,
    UsageLedger,
    VisualCandidate,
)
from app.providers.base import ImageGenerationProvider, ProviderError, TextGenerationProvider
from app.providers.registry import ensure_default_providers, resolve_provider_credential_status
from app.schemas.storyboard import (
    ProjectBibleCreateRequest,
    ProjectBibleResponse,
    ProjectBibleUpdateRequest,
    SceneCreateRequest,
    SceneMergeRequest,
    SceneReorderRequest,
    SceneResponse,
    SceneSplitRequest,
    SceneUpdateRequest,
    StoryboardApproveRequest,
    StoryboardDetailResponse,
    StoryboardGenerateRequest,
    StoryboardRestoreRequest,
    StoryboardVersionResponse,
    StructuredStoryboardOutput,
    VisualApproveRequest,
    VisualCandidateResponse,
    VisualCandidateUpdateRequest,
    VisualGenerateRequest,
    VisualGenerationBatchResponse,
    VisualReferenceAssetResponse,
    VisualWorkspaceResponse,
)

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_REFERENCE_IMAGE_BYTES = 20 * 1024 * 1024  # 20 MB


class SceneLockedError(ValueError):
    """Raised when attempting to mutate an approved/locked scene without unlocking first."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    if not asset_id:
        return None
    return f"/api/v1/assets/{asset_id}"


def _scene_code(order: int) -> str:
    return f"SC-{order:02d}"


def _require_project(db: Session, project_id: str) -> Project:
    project = (
        db.query(Project)
        .options(
            selectinload(Project.brief),
            selectinload(Project.script).selectinload(Script.versions),
        )
        .filter(Project.id == project_id, Project.is_deleted.is_(False))
        .first()
    )
    if not project:
        raise LookupError("Không tìm thấy dự án yêu cầu.")
    return project


def _get_or_create_storyboard(db: Session, project_id: str) -> Storyboard:
    sb = (
        db.query(Storyboard)
        .options(
            selectinload(Storyboard.scenes),
            selectinload(Storyboard.versions),
        )
        .filter(Storyboard.project_id == project_id)
        .first()
    )
    if sb is None:
        sb = Storyboard(
            project_id=project_id,
            current_version_no=1,
            approval_status="DRAFT",
        )
        db.add(sb)
        db.commit()
        db.expire_all()
        sb = (
            db.query(Storyboard)
            .options(
                selectinload(Storyboard.scenes),
                selectinload(Storyboard.versions),
            )
            .filter(Storyboard.id == sb.id)
            .first()
        )
        assert sb is not None
    return sb


def _snapshot_scenes(scenes: list[Scene]) -> list[dict[str, Any]]:
    ordered = sorted(scenes, key=lambda s: s.scene_order)
    return [
        {
            "scene_order": idx + 1,
            "title": s.title,
            "duration_sec": s.duration_sec,
            "narration_text": s.narration_text,
            "visual_description": s.visual_description,
            "shot_type": s.shot_type,
            "camera_angle": s.camera_angle,
            "camera_movement": s.camera_movement,
            "subject_movement": s.subject_movement,
            "lighting": s.lighting,
            "composition": s.composition,
            "mood": s.mood,
            "image_prompt": s.image_prompt,
            "video_prompt": s.video_prompt,
            "approval_status": s.approval_status,
            "selected_image_asset_id": s.selected_image_asset_id,
        }
        for idx, s in enumerate(ordered)
    ]


def _create_storyboard_version(
    db: Session,
    storyboard: Storyboard,
    scenes: list[Scene],
    *,
    change_summary: str,
    generation_metadata: dict[str, Any] | None = None,
) -> StoryboardVersion:
    existing_max = (
        db.query(StoryboardVersion.version_no)
        .filter(StoryboardVersion.storyboard_id == storyboard.id)
        .order_by(StoryboardVersion.version_no.desc())
        .first()
    )
    next_no = (existing_max[0] + 1) if existing_max else 1
    version = StoryboardVersion(
        storyboard_id=storyboard.id,
        version_no=next_no,
        change_summary=change_summary[:255],
        scenes_snapshot_json=_snapshot_scenes(scenes),
        generation_metadata_json=generation_metadata or {},
    )
    storyboard.current_version_no = next_no
    storyboard.updated_at = _utcnow()
    db.add(version)
    return version


def _renumber_scenes(scenes: list[Scene]) -> None:
    ordered = sorted(scenes, key=lambda s: (s.scene_order, s.created_at))
    for idx, sc in enumerate(ordered, start=1):
        sc.scene_order = idx


def _serialize_bibles(db: Session, project_id: str) -> list[ProjectBibleResponse]:
    rows = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project_id)
        .order_by(ProjectBible.bible_type.asc(), ProjectBible.created_at.asc())
        .all()
    )
    return [
        ProjectBibleResponse(
            id=b.id,
            project_id=b.project_id,
            bible_type=b.bible_type,
            name=b.name,
            description=b.description,
            attributes_json=b.attributes_json or {},
            reference_asset_id=b.reference_asset_id,
            reference_image_url=_asset_url(b.reference_asset_id),
            locked=b.locked,
            created_at=b.created_at,
            updated_at=b.updated_at,
        )
        for b in rows
    ]


def _serialize_scenes(db: Session, scenes: list[Scene]) -> list[SceneResponse]:
    ordered = sorted(scenes, key=lambda s: s.scene_order)
    scene_ids = [s.id for s in ordered]
    counts: dict[str, int] = {}
    if scene_ids:
        rows = (
            db.query(VisualCandidate.scene_id)
            .filter(
                VisualCandidate.scene_id.in_(scene_ids),
                VisualCandidate.status != "REJECTED",
            )
            .all()
        )
        for (sid,) in rows:
            if sid:
                counts[sid] = counts.get(sid, 0) + 1

    result: list[SceneResponse] = []
    cursor = 0
    for sc in ordered:
        start_sec = cursor
        end_sec = cursor + max(1, sc.duration_sec)
        cursor = end_sec
        result.append(
            SceneResponse(
                id=sc.id,
                storyboard_id=sc.storyboard_id,
                project_id=sc.project_id,
                scene_order=sc.scene_order,
                scene_code=_scene_code(sc.scene_order),
                start_sec=start_sec,
                end_sec=end_sec,
                title=sc.title,
                duration_sec=sc.duration_sec,
                narration_text=sc.narration_text,
                visual_description=sc.visual_description,
                shot_type=sc.shot_type,
                camera_angle=sc.camera_angle,
                camera_movement=sc.camera_movement,
                subject_movement=sc.subject_movement,
                lighting=sc.lighting,
                composition=sc.composition,
                mood=sc.mood,
                image_prompt=sc.image_prompt,
                video_prompt=sc.video_prompt,
                approval_status=sc.approval_status,
                selected_image_asset_id=sc.selected_image_asset_id,
                selected_image_url=_asset_url(sc.selected_image_asset_id),
                candidates_count=counts.get(sc.id, 0),
                created_at=sc.created_at,
                updated_at=sc.updated_at,
            )
        )
    return result


def get_storyboard_detail(db: Session, project_id: str) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scenes = _serialize_scenes(db, sb.scenes)
    bibles = _serialize_bibles(db, project.id)

    has_script = bool(project.script and project.script.versions)
    script_approval = project.script.approval_status if project.script else None

    versions = [
        StoryboardVersionResponse(
            id=v.id,
            version_no=v.version_no,
            change_summary=v.change_summary,
            scenes_count=len(v.scenes_snapshot_json or []),
            generation_metadata_json=v.generation_metadata_json or {},
            created_at=v.created_at,
        )
        for v in sorted(sb.versions, key=lambda x: x.version_no, reverse=True)
    ]

    return StoryboardDetailResponse(
        id=sb.id,
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        project_aspect_ratio=project.aspect_ratio,
        has_script=has_script,
        script_approval_status=script_approval,
        current_version_no=sb.current_version_no,
        approval_status=sb.approval_status,
        total_duration_sec=sum(s.duration_sec for s in scenes),
        approved_scenes_count=sum(1 for s in scenes if s.approval_status == "APPROVED"),
        scenes=scenes,
        versions=versions,
        bibles=bibles,
        updated_at=sb.updated_at,
    )


def _build_storyboard_prompt(
    project: Project,
    *,
    preserved_approved_scenes: list[Scene],
    bibles: list[ProjectBible],
    target_scene_count: int | None,
    visual_direction: str | None,
) -> tuple[str, str]:
    script_ver = None
    if project.script and project.script.versions:
        script_ver = next(
            (v for v in project.script.versions if v.id == project.script.current_version_id),
            project.script.versions[0],
        )
    if script_ver is None:
        raise ValueError(
            "Dự án chưa có kịch bản nào. Hãy tạo hoặc nhập kịch bản tại Studio kiến thức trước khi phân rã phân cảnh."
        )

    system_instruction = (
        "Bạn là Đạo diễn hình ảnh (Director of Photography) và Storyboard Artist chuyên nghiệp cho sản xuất video cá nhân.\n"
        "Nhiệm vụ: Chuyển đổi kịch bản đã có thành danh sách phân cảnh (Storyboard) có cấu trúc chặt chẽ, dễ sản xuất ảnh keyframe (M5) và video clip (M6).\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. Toàn bộ nhãn mô tả (title, narration_text, visual_description, shot_type, camera_angle, camera_movement, subject_movement, lighting, composition, mood) viết bằng TIẾNG VIỆT tự nhiên, rõ ràng.\n"
        "2. Trường `image_prompt` và `video_prompt` viết bằng TIẾNG ANH chi tiết, mô tả trực quan chủ thể, bối cảnh, ánh sáng, bố cục, chất liệu và phong cách hình ảnh nhất quán với tỷ lệ khung hình dự án.\n"
        "3. Đảm bảo tổng thời lượng các cảnh hợp lý với thời lượng mục tiêu của dự án.\n"
        "4. Nếu đã có danh sách Character/Location/Visual Bible, giữ nhất quán tuyệt đối diện mạo nhân vật, bối cảnh và bảng màu.\n"
        "5. Nếu có các cảnh ĐÃ DUYỆT cần giữ nguyên, KHÔNG lặp lại nội dung của các cảnh đã duyệt mà chỉ tạo các cảnh bổ sung/tiếp nối cho phần kịch bản còn lại.\n"
        "6. Không bịa đặt số liệu kỹ thuật hay tên thương hiệu không có trong kịch bản."
    )

    sections = script_ver.structured_sections_json or []
    sections_text = "\n".join(
        f"- [{sec.get('time_range', '')}] {sec.get('label', '')}: {sec.get('narration_text', '')}\n"
        f"  Gợi ý hình ảnh sẵn có: {sec.get('visual_suggestion', '')}"
        for sec in sections
    )
    if not sections_text.strip():
        sections_text = script_ver.full_text or ""

    m4_proposals = (script_ver.generation_metadata_json or {}).get("storyboard_proposals") or []
    m4_block = ""
    if m4_proposals:
        lines = [
            f"- Cảnh gợi ý #{p.get('scene_no', idx + 1)}: {p.get('title', '')} "
            f"({p.get('duration_sec', 8)}s | {p.get('shot_type', '')} | {p.get('camera_movement', '')} | {p.get('lighting_color', '')})"
            for idx, p in enumerate(m4_proposals)
        ]
        m4_block = "\nĐề xuất phân cảnh từ bước Áp dụng Kiến thức (M4):\n" + "\n".join(lines) + "\n"

    bible_block = ""
    if bibles:
        lines = [
            f"- [{b.bible_type}] {b.name}: {b.description} (Thuộc tính: {b.attributes_json})"
            for b in bibles
        ]
        bible_block = "\nHồ sơ nhất quán hiện có (Character/Location/Visual Bible):\n" + "\n".join(lines) + "\n"

    approved_block = ""
    if preserved_approved_scenes:
        lines = [
            f"- Cảnh #{s.scene_order} (ĐÃ DUYỆT - GIỮ NGUYÊN): {s.title} ({s.duration_sec}s) — Lời thoại: {s.narration_text[:160]}"
            for s in preserved_approved_scenes
        ]
        approved_block = (
            "\nCác cảnh ĐÃ ĐƯỢC NGƯỜI DÙNG DUYỆT (hệ thống tự động giữ nguyên, chỉ tạo cảnh mới cho phần chưa có):\n"
            + "\n".join(lines)
            + "\n"
        )

    brief_style = project.brief.visual_style if project.brief else "Tài liệu hiện đại"
    brief_tone = project.brief.tone if project.brief else "Chuyên nghiệp, dễ hiểu"
    count_hint = (
        f"Số cảnh mục tiêu cho phần cần tạo: khoảng {target_scene_count} cảnh."
        if target_scene_count
        else "Chia thành 4–10 cảnh có nhịp cắt rõ ràng theo từng ý kịch bản."
    )
    direction_hint = f"Chỉ dẫn thị giác bổ sung từ người dùng: {visual_direction.strip()}\n" if visual_direction and visual_direction.strip() else ""

    prompt = (
        f"Dự án: {project.title}\n"
        f"Nền tảng: {project.platform} | Tỷ lệ khung hình: {project.aspect_ratio} | Thời lượng mục tiêu: {project.target_duration_sec} giây\n"
        f"Phong cách hình ảnh: {brief_style} | Giọng điệu: {brief_tone}\n"
        f"{count_hint}\n"
        f"{direction_hint}"
        f"{bible_block}"
        f"{m4_block}"
        f"{approved_block}\n"
        f"Kịch bản hiện tại ({script_ver.title}):\n{sections_text}\n\n"
        "Hãy trả về JSON đúng schema gồm danh sách phân cảnh (`scenes`) và gợi ý hồ sơ nhất quán (`suggested_bibles` gồm 1–3 mục Character/Location/Visual nếu hữu ích)."
    )
    return system_instruction, prompt


def generate_storyboard_from_script(
    db: Session,
    project_id: str,
    payload: StoryboardGenerateRequest,
    text_provider: TextGenerationProvider,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    existing_bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id)
        .all()
    )

    approved_scenes = [s for s in sb.scenes if s.approval_status == "APPROVED"]
    if not payload.preserve_approved and approved_scenes:
        raise SceneLockedError(
            "Phân cảnh hiện có cảnh đã được duyệt. Hãy mở khóa từng cảnh đã duyệt trước khi tạo lại toàn bộ."
        )

    system_instruction, prompt = _build_storyboard_prompt(
        project,
        preserved_approved_scenes=approved_scenes if payload.preserve_approved else [],
        bibles=existing_bibles,
        target_scene_count=payload.target_scene_count,
        visual_direction=payload.visual_direction,
    )

    job = GenerationJob(
        project_id=project.id,
        job_type="STORYBOARD_GENERATION",
        provider=text_provider.capabilities.provider_key,
        model=payload.model,
        input_json={
            "preserve_approved": payload.preserve_approved,
            "target_scene_count": payload.target_scene_count,
            "preserved_approved_count": len(approved_scenes),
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
            message="Bắt đầu phân rã kịch bản thành danh sách phân cảnh qua Gemini API.",
        )
    )
    db.commit()

    try:
        gen_result = text_provider.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            response_schema=StructuredStoryboardOutput,
            model=payload.model,
            temperature=0.6,
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=exc.message))
        db.commit()
        raise

    data: StructuredStoryboardOutput = gen_result.data

    # Delete ONLY draft scenes; approved scenes remain strictly untouched!
    draft_scenes = [s for s in sb.scenes if s.approval_status != "APPROVED"]
    for sc in draft_scenes:
        db.delete(sc)
    db.flush()

    next_order = len(approved_scenes) + 1
    created_scenes: list[Scene] = []
    for item in data.scenes:
        sc = Scene(
            storyboard_id=sb.id,
            project_id=project.id,
            scene_order=next_order,
            title=item.title.strip() or f"Cảnh {next_order}",
            duration_sec=max(1, int(item.duration_sec)),
            narration_text=item.narration_text.strip(),
            visual_description=item.visual_description.strip(),
            shot_type=item.shot_type.strip() or "Trung cảnh",
            camera_angle=item.camera_angle.strip() or "Ngang tầm mắt",
            camera_movement=item.camera_movement.strip() or "Tĩnh",
            subject_movement=item.subject_movement.strip(),
            lighting=item.lighting.strip(),
            composition=item.composition.strip(),
            mood=item.mood.strip(),
            image_prompt=item.image_prompt.strip(),
            video_prompt=item.video_prompt.strip(),
            approval_status="DRAFT",
        )
        db.add(sc)
        created_scenes.append(sc)
        next_order += 1

    # Optionally auto-populate bibles if project has none yet
    if payload.auto_create_bibles and not existing_bibles and data.suggested_bibles:
        for b_item in data.suggested_bibles[:6]:
            db.add(
                ProjectBible(
                    project_id=project.id,
                    bible_type=b_item.bible_type,
                    name=b_item.name.strip()[:255],
                    description=b_item.description.strip(),
                    attributes_json={
                        "prompt_keywords": b_item.prompt_keywords.strip(),
                        "color_palette": b_item.color_palette.strip(),
                        "lighting_notes": b_item.lighting_notes.strip(),
                    },
                    locked=False,
                )
            )

    db.flush()
    all_scenes = [*approved_scenes, *created_scenes]
    _renumber_scenes(all_scenes)

    summary_note = data.change_summary or "Tạo phân cảnh từ kịch bản bằng AI"
    if approved_scenes:
        summary_note = f"{summary_note} (Giữ nguyên {len(approved_scenes)} cảnh đã duyệt)"

    sb.approval_status = "IN_REVIEW" if all_scenes else "DRAFT"
    _create_storyboard_version(
        db,
        sb,
        all_scenes,
        change_summary=summary_note,
        generation_metadata={
            "provider": gen_result.provider,
            "model": gen_result.model,
            "usage": gen_result.usage.to_dict(),
            "preserved_approved_count": len(approved_scenes),
            "generated_scenes_count": len(created_scenes),
        },
    )

    if project.status in (
        ProjectStatus.DRAFT.value,
        ProjectStatus.SCRIPT_REVIEW.value,
        ProjectStatus.SCRIPT_APPROVED.value,
        ProjectStatus.STORYBOARD_APPROVED.value,
    ):
        project.status = ProjectStatus.STORYBOARD_REVIEW.value
    project.updated_at = _utcnow()

    job.model = gen_result.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = gen_result.usage.to_dict()
    job.output_json = {
        "storyboard_id": sb.id,
        "version_no": sb.current_version_no,
        "generated_scenes": len(created_scenes),
        "preserved_approved_scenes": len(approved_scenes),
    }
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Hoàn tất tạo {len(created_scenes)} cảnh mới (phiên bản v{sb.current_version_no}).",
        )
    )
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=gen_result.provider,
            model=gen_result.model,
            capability=ProviderCapability.TEXT.value,
            input_tokens=gen_result.usage.input_tokens,
            output_tokens=gen_result.usage.output_tokens,
            total_tokens=gen_result.usage.total_tokens,
            usage_units_json={"scenes_generated": len(created_scenes)},
            estimated_cost_usd=None,
            actual_cost_usd=None,
            price_source="UNCONFIGURED",
        )
    )

    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def add_scene(db: Session, project_id: str, payload: SceneCreateRequest) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    ordered = sorted(sb.scenes, key=lambda s: s.scene_order)

    insert_pos = len(ordered)
    if payload.insert_after_scene_id:
        for idx, sc in enumerate(ordered):
            if sc.id == payload.insert_after_scene_id:
                insert_pos = idx + 1
                break

    new_scene = Scene(
        storyboard_id=sb.id,
        project_id=project.id,
        scene_order=insert_pos + 1,
        title=payload.title.strip(),
        duration_sec=payload.duration_sec,
        narration_text=payload.narration_text.strip(),
        visual_description=payload.visual_description.strip(),
        shot_type=payload.shot_type.strip() or "Trung cảnh",
        camera_angle=payload.camera_angle.strip() or "Ngang tầm mắt",
        camera_movement=payload.camera_movement.strip() or "Tĩnh",
        subject_movement=payload.subject_movement.strip(),
        lighting=payload.lighting.strip(),
        composition=payload.composition.strip(),
        mood=payload.mood.strip(),
        image_prompt=payload.image_prompt.strip(),
        video_prompt=payload.video_prompt.strip(),
        approval_status="DRAFT",
    )
    db.add(new_scene)
    ordered.insert(insert_pos, new_scene)
    for idx, sc in enumerate(ordered, start=1):
        sc.scene_order = idx

    sb.approval_status = "IN_REVIEW"
    sb.updated_at = _utcnow()
    if project.status in (ProjectStatus.DRAFT.value, ProjectStatus.SCRIPT_APPROVED.value, ProjectStatus.STORYBOARD_APPROVED.value):
        project.status = ProjectStatus.STORYBOARD_REVIEW.value
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def update_scene(
    db: Session,
    project_id: str,
    scene_id: str,
    payload: SceneUpdateRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    scene = (
        db.query(Scene)
        .filter(Scene.id == scene_id, Scene.project_id == project.id)
        .first()
    )
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")
    if scene.approval_status == "APPROVED":
        raise SceneLockedError(
            "Cảnh này đã được duyệt và đang khóa bảo vệ chống ghi đè. Hãy bấm 'Mở khóa cảnh' trước khi chỉnh sửa."
        )

    for field in (
        "title",
        "duration_sec",
        "narration_text",
        "visual_description",
        "shot_type",
        "camera_angle",
        "camera_movement",
        "subject_movement",
        "lighting",
        "composition",
        "mood",
        "image_prompt",
        "video_prompt",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(scene, field, val.strip() if isinstance(val, str) else val)

    scene.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def delete_scene(db: Session, project_id: str, scene_id: str) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scene = next((s for s in sb.scenes if s.id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")
    if scene.approval_status == "APPROVED":
        raise SceneLockedError(
            "Không thể xóa cảnh đã được duyệt. Hãy mở khóa cảnh trước nếu bạn chắc chắn muốn xóa."
        )

    remaining = [s for s in sb.scenes if s.id != scene_id]
    db.delete(scene)
    _renumber_scenes(remaining)
    sb.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def reorder_scenes(
    db: Session,
    project_id: str,
    payload: SceneReorderRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scene_map = {s.id: s for s in sb.scenes}
    if set(payload.scene_ids) != set(scene_map.keys()) or len(payload.scene_ids) != len(scene_map):
        raise ValueError("Danh sách thứ tự cảnh không khớp với các cảnh hiện có trong dự án.")

    for idx, sid in enumerate(payload.scene_ids, start=1):
        scene_map[sid].scene_order = idx
        scene_map[sid].updated_at = _utcnow()

    sb.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def split_scene(
    db: Session,
    project_id: str,
    scene_id: str,
    payload: SceneSplitRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    ordered = sorted(sb.scenes, key=lambda s: s.scene_order)
    target_idx = next((i for i, s in enumerate(ordered) if s.id == scene_id), None)
    if target_idx is None:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")
    target = ordered[target_idx]
    if target.approval_status == "APPROVED":
        raise SceneLockedError("Không thể tách cảnh đã được duyệt. Hãy mở khóa cảnh trước.")

    narration = target.narration_text.strip()
    if payload.split_narration_at is not None and 0 < payload.split_narration_at < len(narration):
        part_a = narration[: payload.split_narration_at].strip()
        part_b = narration[payload.split_narration_at :].strip()
    elif len(narration) > 20:
        mid = len(narration) // 2
        dot_pos = narration.find(".", mid)
        space_pos = narration.find(" ", mid)
        cut = dot_pos + 1 if 0 < dot_pos < len(narration) - 4 else (space_pos if space_pos > 0 else mid)
        part_a = narration[:cut].strip()
        part_b = narration[cut:].strip()
    else:
        part_a = narration
        part_b = narration

    dur_a = max(2, target.duration_sec // 2)
    dur_b = max(2, target.duration_sec - dur_a)

    target.duration_sec = dur_a
    target.narration_text = part_a
    if not target.title.endswith("(Phần 1)"):
        target.title = f"{target.title} (Phần 1)"
    target.updated_at = _utcnow()

    base_title = target.title.removesuffix(" (Phần 1)")
    second = Scene(
        storyboard_id=sb.id,
        project_id=project.id,
        scene_order=target.scene_order + 1,
        title=f"{base_title} (Phần 2)",
        duration_sec=dur_b,
        narration_text=part_b,
        visual_description=target.visual_description,
        shot_type=target.shot_type,
        camera_angle=target.camera_angle,
        camera_movement=target.camera_movement,
        subject_movement=target.subject_movement,
        lighting=target.lighting,
        composition=target.composition,
        mood=target.mood,
        image_prompt=target.image_prompt,
        video_prompt=target.video_prompt,
        approval_status="DRAFT",
    )
    db.add(second)
    ordered.insert(target_idx + 1, second)
    for idx, sc in enumerate(ordered, start=1):
        sc.scene_order = idx

    sb.approval_status = "IN_REVIEW"
    sb.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def merge_scenes(
    db: Session,
    project_id: str,
    payload: SceneMergeRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    ordered = sorted(sb.scenes, key=lambda s: s.scene_order)
    first = next((s for s in ordered if s.id == payload.first_scene_id), None)
    second = next((s for s in ordered if s.id == payload.second_scene_id), None)
    if not first or not second or first.id == second.id:
        raise ValueError("Cần chọn 2 phân cảnh hợp lệ khác nhau để gộp.")
    if first.approval_status == "APPROVED" or second.approval_status == "APPROVED":
        raise SceneLockedError("Không thể gộp khi một trong hai cảnh đang ở trạng thái Đã duyệt.")

    if first.scene_order > second.scene_order:
        first, second = second, first

    first.duration_sec = first.duration_sec + second.duration_sec
    first.narration_text = "\n".join(t for t in (first.narration_text.strip(), second.narration_text.strip()) if t)
    first.visual_description = "\n".join(
        t for t in (first.visual_description.strip(), second.visual_description.strip()) if t
    )
    if second.image_prompt.strip() and second.image_prompt.strip() != first.image_prompt.strip():
        first.image_prompt = (
            f"{first.image_prompt.strip()}; {second.image_prompt.strip()}".strip("; ")
        )
    if not first.selected_image_asset_id and second.selected_image_asset_id:
        first.selected_image_asset_id = second.selected_image_asset_id
    first.updated_at = _utcnow()

    # Re-point any candidates from second scene to first scene
    db.query(VisualCandidate).filter(VisualCandidate.scene_id == second.id).update(
        {VisualCandidate.scene_id: first.id}
    )

    remaining = [s for s in ordered if s.id != second.id]
    db.delete(second)
    _renumber_scenes(remaining)
    sb.approval_status = "IN_REVIEW"
    sb.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def approve_scene(db: Session, project_id: str, scene_id: str) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scene = next((s for s in sb.scenes if s.id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")
    scene.approval_status = "APPROVED"
    scene.updated_at = _utcnow()

    if sb.scenes and all(s.approval_status == "APPROVED" for s in sb.scenes):
        sb.approval_status = "APPROVED"
        if project.status in (ProjectStatus.DRAFT.value, ProjectStatus.SCRIPT_APPROVED.value, ProjectStatus.STORYBOARD_REVIEW.value):
            project.status = ProjectStatus.STORYBOARD_APPROVED.value
    else:
        sb.approval_status = "IN_REVIEW"
    sb.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def unlock_scene(db: Session, project_id: str, scene_id: str) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scene = next((s for s in sb.scenes if s.id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")
    scene.approval_status = "DRAFT"
    scene.updated_at = _utcnow()
    sb.approval_status = "IN_REVIEW"
    sb.updated_at = _utcnow()
    if project.status == ProjectStatus.STORYBOARD_APPROVED.value:
        project.status = ProjectStatus.STORYBOARD_REVIEW.value
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def approve_storyboard(
    db: Session,
    project_id: str,
    payload: StoryboardApproveRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    if not sb.scenes:
        raise ValueError("Chưa có phân cảnh nào để duyệt. Hãy tạo phân cảnh từ kịch bản hoặc thêm cảnh trước.")

    for sc in sb.scenes:
        sc.approval_status = "APPROVED"
        sc.updated_at = _utcnow()

    sb.approval_status = "APPROVED"
    _create_storyboard_version(
        db,
        sb,
        sb.scenes,
        change_summary=payload.user_note or "Người dùng phê duyệt toàn bộ phân cảnh.",
        generation_metadata={"event": "STORYBOARD_APPROVED"},
    )
    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.STORYBOARD.value,
            target_id=sb.id,
            state=ApprovalState.APPROVED.value,
            user_note=payload.user_note or f"Đã duyệt {len(sb.scenes)} phân cảnh (v{sb.current_version_no}).",
        )
    )
    if project.status in (
        ProjectStatus.DRAFT.value,
        ProjectStatus.SCRIPT_REVIEW.value,
        ProjectStatus.SCRIPT_APPROVED.value,
        ProjectStatus.STORYBOARD_REVIEW.value,
    ):
        project.status = ProjectStatus.STORYBOARD_APPROVED.value
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


def restore_storyboard_version(
    db: Session,
    project_id: str,
    payload: StoryboardRestoreRequest,
) -> StoryboardDetailResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    if any(s.approval_status == "APPROVED" for s in sb.scenes):
        raise SceneLockedError(
            "Không thể khôi phục phiên bản khi vẫn còn cảnh đang ở trạng thái Đã duyệt. Hãy mở khóa các cảnh trước."
        )
    target_ver = next((v for v in sb.versions if v.version_no == payload.version_no), None)
    if not target_ver:
        raise LookupError(f"Không tìm thấy phiên bản phân cảnh v{payload.version_no}.")

    for sc in list(sb.scenes):
        db.delete(sc)
    db.flush()

    restored: list[Scene] = []
    for idx, item in enumerate(target_ver.scenes_snapshot_json or [], start=1):
        sc = Scene(
            storyboard_id=sb.id,
            project_id=project.id,
            scene_order=idx,
            title=str(item.get("title") or f"Cảnh {idx}"),
            duration_sec=max(1, int(item.get("duration_sec") or 8)),
            narration_text=str(item.get("narration_text") or ""),
            visual_description=str(item.get("visual_description") or ""),
            shot_type=str(item.get("shot_type") or "Trung cảnh"),
            camera_angle=str(item.get("camera_angle") or "Ngang tầm mắt"),
            camera_movement=str(item.get("camera_movement") or "Tĩnh"),
            subject_movement=str(item.get("subject_movement") or ""),
            lighting=str(item.get("lighting") or ""),
            composition=str(item.get("composition") or ""),
            mood=str(item.get("mood") or ""),
            image_prompt=str(item.get("image_prompt") or ""),
            video_prompt=str(item.get("video_prompt") or ""),
            approval_status="DRAFT",
            selected_image_asset_id=item.get("selected_image_asset_id"),
        )
        db.add(sc)
        restored.append(sc)

    sb.approval_status = "IN_REVIEW" if restored else "DRAFT"
    _create_storyboard_version(
        db,
        sb,
        restored,
        change_summary=f"Khôi phục từ phiên bản v{payload.version_no}",
        generation_metadata={"restored_from_version": payload.version_no},
    )
    db.commit()
    db.expire_all()
    return get_storyboard_detail(db, project.id)


# --- Project Bibles (Character / Location / Visual) ---


def list_bibles(db: Session, project_id: str) -> list[ProjectBibleResponse]:
    _require_project(db, project_id)
    return _serialize_bibles(db, project_id)


def create_bible(
    db: Session,
    project_id: str,
    payload: ProjectBibleCreateRequest,
) -> ProjectBibleResponse:
    project = _require_project(db, project_id)
    row = ProjectBible(
        project_id=project.id,
        bible_type=payload.bible_type,
        name=payload.name.strip(),
        description=payload.description.strip(),
        attributes_json=payload.attributes_json or {},
        locked=payload.locked,
    )
    db.add(row)
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    return ProjectBibleResponse(
        id=row.id,
        project_id=row.project_id,
        bible_type=row.bible_type,
        name=row.name,
        description=row.description,
        attributes_json=row.attributes_json or {},
        reference_asset_id=row.reference_asset_id,
        reference_image_url=_asset_url(row.reference_asset_id),
        locked=row.locked,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def update_bible(
    db: Session,
    project_id: str,
    bible_id: str,
    payload: ProjectBibleUpdateRequest,
) -> ProjectBibleResponse:
    _require_project(db, project_id)
    row = (
        db.query(ProjectBible)
        .filter(ProjectBible.id == bible_id, ProjectBible.project_id == project_id)
        .first()
    )
    if not row:
        raise LookupError("Không tìm thấy hồ sơ Bible yêu cầu.")
    if payload.bible_type is not None:
        row.bible_type = payload.bible_type
    if payload.name is not None:
        row.name = payload.name.strip()
    if payload.description is not None:
        row.description = payload.description.strip()
    if payload.attributes_json is not None:
        row.attributes_json = payload.attributes_json
    if payload.locked is not None:
        row.locked = payload.locked
    if payload.reference_asset_id is not None:
        row.reference_asset_id = payload.reference_asset_id or None
    row.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    return ProjectBibleResponse(
        id=row.id,
        project_id=row.project_id,
        bible_type=row.bible_type,
        name=row.name,
        description=row.description,
        attributes_json=row.attributes_json or {},
        reference_asset_id=row.reference_asset_id,
        reference_image_url=_asset_url(row.reference_asset_id),
        locked=row.locked,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def delete_bible(db: Session, project_id: str, bible_id: str) -> None:
    _require_project(db, project_id)
    row = (
        db.query(ProjectBible)
        .filter(ProjectBible.id == bible_id, ProjectBible.project_id == project_id)
        .first()
    )
    if not row:
        raise LookupError("Không tìm thấy hồ sơ Bible yêu cầu.")
    db.delete(row)
    db.commit()


def _save_image_bytes_as_asset(
    db: Session,
    *,
    project_id: str,
    subdir: str,
    raw_bytes: bytes,
    original_filename: str,
    metadata_json: dict[str, Any],
) -> Asset:
    if not raw_bytes:
        raise ValueError("Tệp hình ảnh rỗng.")
    if len(raw_bytes) > MAX_REFERENCE_IMAGE_BYTES:
        raise ValueError("Kích thước ảnh vượt quá giới hạn 20MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            fmt = (img.format or "PNG").upper()
    except Exception as exc:
        raise ValueError("Tệp tải lên không phải hình ảnh hợp lệ (PNG, JPG, WebP).") from exc

    ext_map = {"PNG": (".png", "image/png"), "JPEG": (".jpg", "image/jpeg"), "WEBP": (".webp", "image/webp")}
    ext, mime_type = ext_map.get(fmt, (".png", "image/png"))

    project_dir = ensure_project_storage(project_id)
    storage_root = ensure_storage_root().resolve()
    file_name = f"{uuid.uuid4().hex[:12]}_{sanitize_segment(Path(original_filename).stem)[:40]}{ext}"
    dest = (project_dir / subdir / file_name).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw_bytes)

    rel_path = dest.relative_to(storage_root).as_posix()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    asset = Asset(
        media_type="IMAGE",
        relative_path=rel_path,
        original_filename=original_filename[:255],
        mime_type=mime_type,
        size_bytes=len(raw_bytes),
        sha256=digest,
        width=width,
        height=height,
        metadata_json=metadata_json,
    )
    db.add(asset)
    db.flush()
    return asset


def upload_bible_reference_image(
    db: Session,
    project_id: str,
    bible_id: str,
    file: UploadFile,
) -> ProjectBibleResponse:
    _require_project(db, project_id)
    row = (
        db.query(ProjectBible)
        .filter(ProjectBible.id == bible_id, ProjectBible.project_id == project_id)
        .first()
    )
    if not row:
        raise LookupError("Không tìm thấy hồ sơ Bible yêu cầu.")

    filename = file.filename or "bible_reference.png"
    ext = Path(filename).suffix.lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Chỉ hỗ trợ ảnh tham chiếu định dạng PNG, JPG hoặc WebP.")

    raw_bytes = file.file.read()
    asset = _save_image_bytes_as_asset(
        db,
        project_id=project_id,
        subdir="references",
        raw_bytes=raw_bytes,
        original_filename=filename,
        metadata_json={
            "project_id": project_id,
            "role": "bible_reference",
            "bible_id": row.id,
            "bible_type": row.bible_type,
            "label": row.name,
        },
    )
    row.reference_asset_id = asset.id
    row.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    return ProjectBibleResponse(
        id=row.id,
        project_id=row.project_id,
        bible_type=row.bible_type,
        name=row.name,
        description=row.description,
        attributes_json=row.attributes_json or {},
        reference_asset_id=row.reference_asset_id,
        reference_image_url=_asset_url(row.reference_asset_id),
        locked=row.locked,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# --- Visual Studio ---


def upload_project_reference_image(
    db: Session,
    project_id: str,
    file: UploadFile,
    *,
    label: str | None = None,
) -> VisualReferenceAssetResponse:
    project = _require_project(db, project_id)
    filename = file.filename or "reference.png"
    ext = Path(filename).suffix.lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Chỉ hỗ trợ ảnh tham chiếu định dạng PNG, JPG hoặc WebP.")

    raw_bytes = file.file.read()
    clean_label = (label or Path(filename).stem).strip()[:120] or "Ảnh tham chiếu"
    asset = _save_image_bytes_as_asset(
        db,
        project_id=project.id,
        subdir="references",
        raw_bytes=raw_bytes,
        original_filename=filename,
        metadata_json={
            "project_id": project.id,
            "role": "visual_reference",
            "label": clean_label,
        },
    )
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(asset)
    return VisualReferenceAssetResponse(
        asset_id=asset.id,
        label=clean_label,
        original_filename=asset.original_filename,
        mime_type=asset.mime_type,
        width=asset.width,
        height=asset.height,
        size_bytes=asset.size_bytes,
        url=_asset_url(asset.id) or "",
        source_kind="PROJECT_REFERENCE",
        created_at=asset.created_at,
    )


def _serialize_candidate(
    cand: VisualCandidate,
    scene_lookup: dict[str, Scene],
) -> VisualCandidateResponse:
    sc = scene_lookup.get(cand.scene_id) if cand.scene_id else None
    asset = cand.asset
    return VisualCandidateResponse(
        id=cand.id,
        project_id=cand.project_id,
        scene_id=cand.scene_id,
        scene_title=sc.title if sc else None,
        scene_code=_scene_code(sc.scene_order) if sc else None,
        bible_id=cand.bible_id,
        job_id=cand.job_id,
        asset_id=cand.asset_id,
        asset_url=_asset_url(cand.asset_id) or "",
        width=asset.width if asset else None,
        height=asset.height if asset else None,
        mime_type=asset.mime_type if asset else "image/png",
        size_bytes=asset.size_bytes if asset else 0,
        provider=cand.provider,
        model=cand.model,
        prompt=cand.prompt,
        parameters_json=cand.parameters_json or {},
        reference_asset_ids=list(cand.reference_asset_ids_json or []),
        status=cand.status,
        is_favorite=cand.is_favorite,
        created_at=cand.created_at,
    )


def get_visual_workspace(db: Session, project_id: str) -> VisualWorkspaceResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    scenes_serialized = _serialize_scenes(db, sb.scenes)
    scene_lookup = {s.id: s for s in sb.scenes}
    bibles = _serialize_bibles(db, project.id)

    providers = ensure_default_providers(db)
    img_cfg = next((p for p in providers if p.provider_key == "gemini_image"), None)
    configured = False
    model_name = "gemini-2.5-flash-image"
    if img_cfg:
        configured, _ = resolve_provider_credential_status(img_cfg)
        model_name = img_cfg.default_model or model_name

    # Gather reference assets belonging to this project (uploaded references + bible references)
    prefix = f"projects/{sanitize_segment(project.id)}/references/"
    ref_asset_rows = (
        db.query(Asset)
        .filter(Asset.media_type == "IMAGE", Asset.relative_path.like(f"{prefix}%"))
        .order_by(Asset.created_at.desc())
        .all()
    )
    bible_by_asset = {b.reference_asset_id: b for b in bibles if b.reference_asset_id}
    reference_assets: list[VisualReferenceAssetResponse] = []
    for asset in ref_asset_rows:
        meta = asset.metadata_json or {}
        linked_bible = bible_by_asset.get(asset.id)
        reference_assets.append(
            VisualReferenceAssetResponse(
                asset_id=asset.id,
                label=str(
                    linked_bible.name
                    if linked_bible
                    else meta.get("label") or asset.original_filename or "Ảnh tham chiếu"
                ),
                original_filename=asset.original_filename,
                mime_type=asset.mime_type,
                width=asset.width,
                height=asset.height,
                size_bytes=asset.size_bytes,
                url=_asset_url(asset.id) or "",
                source_kind="BIBLE_REFERENCE" if linked_bible else "PROJECT_REFERENCE",
                bible_id=linked_bible.id if linked_bible else None,
                bible_type=linked_bible.bible_type if linked_bible else None,
                created_at=asset.created_at,
            )
        )

    cand_rows = (
        db.query(VisualCandidate)
        .options(selectinload(VisualCandidate.asset))
        .filter(VisualCandidate.project_id == project.id)
        .order_by(VisualCandidate.created_at.desc())
        .all()
    )
    candidates = [_serialize_candidate(c, scene_lookup) for c in cand_rows]

    return VisualWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        project_aspect_ratio=project.aspect_ratio,
        provider_configured=configured,
        provider_key="gemini_image",
        provider_model=model_name,
        pricing_notice=(
            "Chi phí ước tính: Chưa xác định (tùy thuộc biểu phí Gemini API theo tài khoản/khu vực). "
            "Mặc định mỗi lần tạo 2 ứng viên (tối đa 4) và luôn ghi nhận Usage Ledger thực tế."
        ),
        scenes=scenes_serialized,
        bibles=bibles,
        reference_assets=reference_assets,
        candidates=candidates,
    )


def generate_visual_candidates(
    db: Session,
    project_id: str,
    payload: VisualGenerateRequest,
    image_provider: ImageGenerationProvider,
) -> VisualGenerationBatchResponse:
    project = _require_project(db, project_id)
    if not payload.confirm_generation:
        raise ValueError(
            "Vui lòng xác nhận rõ thao tác tạo ảnh (confirm_generation=true) trước khi gửi yêu cầu tới Image Provider."
        )

    sb = _get_or_create_storyboard(db, project.id)
    scene_lookup = {s.id: s for s in sb.scenes}
    if payload.scene_id and payload.scene_id not in scene_lookup:
        raise LookupError("Không tìm thấy phân cảnh được gắn cho yêu cầu tạo ảnh.")

    # Collect explicit reference assets + locked bibles
    ref_ids: list[str] = list(dict.fromkeys(payload.reference_asset_ids))
    bible_rows = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id)
        .all()
    )
    bible_context_lines: list[str] = []
    if payload.include_locked_bibles:
        for b in bible_rows:
            if b.locked:
                kw = (b.attributes_json or {}).get("prompt_keywords", "")
                line = f"[{b.bible_type} - {b.name}]: {b.description}"
                if kw:
                    line += f" ({kw})"
                bible_context_lines.append(line)
                if b.reference_asset_id and b.reference_asset_id not in ref_ids:
                    ref_ids.append(b.reference_asset_id)

    ref_paths: list[str] = []
    valid_ref_ids: list[str] = []
    if ref_ids:
        assets = db.query(Asset).filter(Asset.id.in_(ref_ids)).all()
        asset_by_id = {a.id: a for a in assets}
        for rid in ref_ids:
            asset = asset_by_id.get(rid)
            if not asset:
                continue
            try:
                p = resolve_storage_path(asset.relative_path)
            except ValueError:
                continue
            if p.exists() and p.is_file():
                ref_paths.append(str(p))
                valid_ref_ids.append(rid)

    full_prompt = payload.prompt.strip()
    if bible_context_lines:
        full_prompt = (
            f"{full_prompt}\n\n"
            "Project Consistency Bibles (MUST follow):\n"
            + "\n".join(bible_context_lines)
        )

    safe_count = max(1, min(int(payload.num_candidates), 4))
    aspect_ratio = payload.aspect_ratio or project.aspect_ratio or "16:9"

    job = GenerationJob(
        project_id=project.id,
        job_type="VISUAL_IMAGE_GENERATION",
        provider=image_provider.capabilities.provider_key,
        model=payload.model,
        input_json={
            "scene_id": payload.scene_id,
            "bible_id": payload.bible_id,
            "aspect_ratio": aspect_ratio,
            "num_candidates": safe_count,
            "reference_asset_ids": valid_ref_ids,
            "include_locked_bibles": payload.include_locked_bibles,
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
            message=f"Bắt đầu tạo {safe_count} ứng viên hình ảnh ({aspect_ratio}) qua {image_provider.capabilities.display_name}.",
        )
    )
    db.commit()

    try:
        result = image_provider.generate_images(
            prompt=full_prompt,
            aspect_ratio=aspect_ratio,
            num_candidates=safe_count,
            reference_image_paths=ref_paths,
            style_hint=payload.style_hint,
            model=payload.model,
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=exc.message))
        db.commit()
        raise

    created_candidates: list[VisualCandidate] = []
    for idx, img_item in enumerate(result.images, start=1):
        asset = _save_image_bytes_as_asset(
            db,
            project_id=project.id,
            subdir="images",
            raw_bytes=img_item.image_bytes,
            original_filename=f"visual_{idx}.png",
            metadata_json={
                "project_id": project.id,
                "scene_id": payload.scene_id,
                "bible_id": payload.bible_id,
                "job_id": job.id,
                "provider": result.provider,
                "model": result.model,
                "aspect_ratio": aspect_ratio,
            },
        )
        cand = VisualCandidate(
            project_id=project.id,
            scene_id=payload.scene_id,
            bible_id=payload.bible_id,
            job_id=job.id,
            asset_id=asset.id,
            provider=result.provider,
            model=result.model,
            prompt=payload.prompt.strip(),
            parameters_json={
                "aspect_ratio": aspect_ratio,
                "style_hint": payload.style_hint or "",
                "num_candidates": safe_count,
                "include_locked_bibles": payload.include_locked_bibles,
                "candidate_index": idx,
            },
            reference_asset_ids_json=valid_ref_ids,
            status="CANDIDATE",
            is_favorite=False,
        )
        cand.asset = asset
        db.add(cand)
        created_candidates.append(cand)

    if project.status in (
        ProjectStatus.DRAFT.value,
        ProjectStatus.SCRIPT_APPROVED.value,
        ProjectStatus.STORYBOARD_REVIEW.value,
        ProjectStatus.STORYBOARD_APPROVED.value,
    ):
        project.status = ProjectStatus.VISUAL_REVIEW.value
    project.updated_at = _utcnow()

    job.model = result.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = result.usage.to_dict()
    job.output_json = {
        "candidate_ids": [c.id for c in created_candidates],
        "images_generated": len(created_candidates),
    }
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Đã tạo thành công {len(created_candidates)} ứng viên hình ảnh ({result.model}).",
        )
    )
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=result.provider,
            model=result.model,
            capability=ProviderCapability.IMAGE.value,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            total_tokens=result.usage.total_tokens,
            usage_units_json={
                "images_generated": len(created_candidates),
                "aspect_ratio": aspect_ratio,
            },
            estimated_cost_usd=None,
            actual_cost_usd=None,
            price_source="UNCONFIGURED",
        )
    )

    db.commit()
    db.expire_all()

    cand_ids = [c.id for c in created_candidates]
    reloaded = (
        db.query(VisualCandidate)
        .options(selectinload(VisualCandidate.asset))
        .filter(VisualCandidate.id.in_(cand_ids))
        .order_by(VisualCandidate.created_at.asc())
        .all()
    )
    return VisualGenerationBatchResponse(
        job_id=job.id,
        provider=result.provider,
        model=result.model,
        candidates=[_serialize_candidate(c, scene_lookup) for c in reloaded],
        usage=result.usage.to_dict(),
    )


def update_visual_candidate(
    db: Session,
    project_id: str,
    candidate_id: str,
    payload: VisualCandidateUpdateRequest,
) -> VisualCandidateResponse:
    project = _require_project(db, project_id)
    cand = (
        db.query(VisualCandidate)
        .options(selectinload(VisualCandidate.asset))
        .filter(VisualCandidate.id == candidate_id, VisualCandidate.project_id == project.id)
        .first()
    )
    if not cand:
        raise LookupError("Không tìm thấy ứng viên hình ảnh yêu cầu.")

    if payload.is_favorite is not None:
        cand.is_favorite = payload.is_favorite

    target_scene_id = payload.attach_to_scene_id or cand.scene_id
    if payload.attach_to_scene_id:
        scene = (
            db.query(Scene)
            .filter(Scene.id == payload.attach_to_scene_id, Scene.project_id == project.id)
            .first()
        )
        if not scene:
            raise LookupError("Không tìm thấy phân cảnh để gắn ảnh.")
        cand.scene_id = scene.id
        # Demote any previously selected candidate for this scene
        db.query(VisualCandidate).filter(
            VisualCandidate.project_id == project.id,
            VisualCandidate.scene_id == scene.id,
            VisualCandidate.id != cand.id,
            VisualCandidate.status == "SELECTED",
        ).update({VisualCandidate.status: "CANDIDATE"})
        cand.status = "SELECTED"
        scene.selected_image_asset_id = cand.asset_id
        scene.updated_at = _utcnow()
    elif payload.status is not None:
        cand.status = payload.status
        if payload.status == "SELECTED" and target_scene_id:
            scene = (
                db.query(Scene)
                .filter(Scene.id == target_scene_id, Scene.project_id == project.id)
                .first()
            )
            if scene:
                db.query(VisualCandidate).filter(
                    VisualCandidate.project_id == project.id,
                    VisualCandidate.scene_id == scene.id,
                    VisualCandidate.id != cand.id,
                    VisualCandidate.status == "SELECTED",
                ).update({VisualCandidate.status: "CANDIDATE"})
                scene.selected_image_asset_id = cand.asset_id
                scene.updated_at = _utcnow()
        elif payload.status in ("REJECTED", "CANDIDATE") and target_scene_id:
            scene = (
                db.query(Scene)
                .filter(
                    Scene.id == target_scene_id,
                    Scene.project_id == project.id,
                    Scene.selected_image_asset_id == cand.asset_id,
                )
                .first()
            )
            if scene:
                scene.selected_image_asset_id = None
                scene.updated_at = _utcnow()

    if payload.attach_to_bible_id:
        bible = (
            db.query(ProjectBible)
            .filter(ProjectBible.id == payload.attach_to_bible_id, ProjectBible.project_id == project.id)
            .first()
        )
        if not bible:
            raise LookupError("Không tìm thấy hồ sơ Bible để gắn ảnh.")
        bible.reference_asset_id = cand.asset_id
        bible.updated_at = _utcnow()
        cand.bible_id = bible.id

    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()

    sb = _get_or_create_storyboard(db, project.id)
    scene_lookup = {s.id: s for s in sb.scenes}
    reloaded = (
        db.query(VisualCandidate)
        .options(selectinload(VisualCandidate.asset))
        .filter(VisualCandidate.id == candidate_id)
        .first()
    )
    assert reloaded is not None
    return _serialize_candidate(reloaded, scene_lookup)


def delete_visual_candidate(db: Session, project_id: str, candidate_id: str) -> None:
    project = _require_project(db, project_id)
    cand = (
        db.query(VisualCandidate)
        .filter(VisualCandidate.id == candidate_id, VisualCandidate.project_id == project.id)
        .first()
    )
    if not cand:
        raise LookupError("Không tìm thấy ứng viên hình ảnh yêu cầu.")

    # Unlink from any scene referencing this asset
    db.query(Scene).filter(
        Scene.project_id == project.id,
        Scene.selected_image_asset_id == cand.asset_id,
    ).update({Scene.selected_image_asset_id: None})
    db.delete(cand)
    project.updated_at = _utcnow()
    db.commit()


def approve_visuals(
    db: Session,
    project_id: str,
    payload: VisualApproveRequest,
) -> VisualWorkspaceResponse:
    project = _require_project(db, project_id)
    sb = _get_or_create_storyboard(db, project.id)
    selected_count = sum(1 for s in sb.scenes if s.selected_image_asset_id)
    if not sb.scenes or selected_count == 0:
        raise ValueError("Cần chọn ít nhất một khung hình chủ đạo cho phân cảnh trước khi phê duyệt hình ảnh.")

    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.VISUAL.value,
            target_id=sb.id,
            state=ApprovalState.APPROVED.value,
            user_note=payload.user_note or f"Đã duyệt bộ khung hình ({selected_count}/{len(sb.scenes)} cảnh có ảnh chọn).",
        )
    )
    project.status = ProjectStatus.VISUAL_APPROVED.value
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()
    return get_visual_workspace(db, project.id)
