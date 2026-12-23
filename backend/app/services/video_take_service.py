from __future__ import annotations

import hashlib
import json
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session, selectinload

from app.core.storage import (
    ensure_project_storage,
    ensure_storage_root,
    resolve_storage_path,
    sanitize_segment,
)
from app.models import (
    Asset,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectBible,
    ProjectStatus,
    ProviderCapability,
    Scene,
    Storyboard,
    UsageLedger,
    VideoTake,
)
from app.providers.base import ProviderError, VideoGenerationProvider
from app.providers.google_veo import KlingVideoProvider
from app.providers.registry import ensure_default_providers, resolve_provider_credential_status
from app.schemas.production import (
    FlowHandoffExportResponse,
    VideoCapabilityResponse,
    VideoPreflightResponse,
    VideoSceneSummaryItem,
    VideoTakeGenerateRequest,
    VideoTakeResponse,
    VideoTakeUpdateRequest,
    VideoWorkspaceResponse,
)
from app.services import media_service
from app.services.system_service import get_app_settings_payload

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


def _scene_code(order: int) -> str:
    return f"SC-{order:02d}"


def _require_project(db: Session, project_id: str) -> Project:
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.is_deleted.is_(False))
        .first()
    )
    if not proj:
        raise LookupError("Không tìm thấy dự án yêu cầu.")
    return proj


def _get_project_scenes(db: Session, project_id: str) -> list[Scene]:
    sb = (
        db.query(Storyboard)
        .options(selectinload(Storyboard.scenes))
        .filter(Storyboard.project_id == project_id)
        .first()
    )
    if not sb:
        return []
    return sorted(sb.scenes, key=lambda s: s.scene_order)


def _build_capabilities(db: Session, video_provider: VideoGenerationProvider) -> list[VideoCapabilityResponse]:
    configs = {p.provider_key: p for p in ensure_default_providers(db)}
    veo_spec = video_provider.capability_spec()
    veo_cfg = configs.get("google_veo")
    veo_configured = video_provider.is_configured()

    kling = KlingVideoProvider()
    kling_spec = kling.capability_spec()
    kling_cfg = configs.get("kling_video")

    return [
        VideoCapabilityResponse(
            provider_key=veo_spec.provider_key,
            display_name=veo_spec.display_name,
            configured=veo_configured,
            default_model=(veo_cfg.default_model if veo_cfg and veo_cfg.default_model else "veo-3.1-fast-generate-preview"),
            supported_aspect_ratios=veo_spec.supported_aspect_ratios,
            supported_durations_sec=veo_spec.supported_durations_sec,
            supported_resolutions=veo_spec.supported_resolutions,
            supports_image_to_video=veo_spec.supports_image_to_video,
            supports_negative_prompt=veo_spec.supports_negative_prompt,
            supports_camera_control=veo_spec.supports_camera_control,
            supports_character_lock=veo_spec.supports_character_lock,
            max_takes_per_request=veo_spec.max_takes_per_request,
            notes=veo_spec.notes,
        ),
        VideoCapabilityResponse(
            provider_key="google_flow_handoff",
            display_name="Google Flow (Handoff / Import thủ công)",
            configured=True,
            default_model="manual-handoff",
            supported_aspect_ratios=["16:9", "9:16", "1:1"],
            supported_durations_sec=[4, 6, 8, 10],
            supported_resolutions=["720p", "1080p"],
            supports_image_to_video=True,
            supports_negative_prompt=False,
            supports_camera_control=False,
            supports_character_lock=False,
            max_takes_per_request=1,
            notes="Xuất gói prompt + ảnh tham chiếu, tự thao tác trên Google Flow rồi nhập lại MP4 cục bộ (không scraping).",
        ),
        VideoCapabilityResponse(
            provider_key=kling_spec.provider_key,
            display_name=kling_spec.display_name,
            configured=kling.is_configured(),
            default_model=(kling_cfg.default_model if kling_cfg and kling_cfg.default_model else "pending-config"),
            supported_aspect_ratios=kling_spec.supported_aspect_ratios,
            supported_durations_sec=kling_spec.supported_durations_sec,
            supported_resolutions=kling_spec.supported_resolutions,
            supports_image_to_video=kling_spec.supports_image_to_video,
            supports_negative_prompt=kling_spec.supports_negative_prompt,
            supports_camera_control=False,
            supports_character_lock=False,
            max_takes_per_request=2,
            notes=kling_spec.notes,
        ),
    ]


def compute_preflight(
    db: Session,
    project_id: str,
    video_provider: VideoGenerationProvider,
    scene_id: str | None = None,
) -> VideoPreflightResponse:
    app_settings = get_app_settings_payload(db)
    inflight_q = db.query(GenerationJob).filter(
        GenerationJob.project_id == project_id,
        GenerationJob.job_type == "VIDEO_TAKE_GENERATION",
        GenerationJob.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value, JobStatus.WAITING_PROVIDER.value]),
    )
    active_inflight = inflight_q.count()
    month_requests = (
        db.query(UsageLedger)
        .filter(UsageLedger.capability == ProviderCapability.VIDEO.value)
        .count()
    )

    warnings: list[str] = []
    configured = video_provider.is_configured()
    if not configured:
        warnings.append("Chưa cấu hình GEMINI_API_KEY cho Google Veo API. Bạn vẫn có thể dùng Google Flow Handoff/Import.")
    if active_inflight > 0:
        warnings.append(
            f"Đang có {active_inflight} tác vụ tạo video đang chạy hoặc chờ nhà cung cấp. Không gửi lặp để tránh chi phí kép."
        )
    if scene_id:
        takes_on_scene = (
            db.query(VideoTake)
            .filter(VideoTake.project_id == project_id, VideoTake.scene_id == scene_id)
            .count()
        )
        if takes_on_scene >= 4:
            warnings.append(f"Phân cảnh này đã có {takes_on_scene} take. Hãy cân nhắc chọn take hiện có trước khi tạo thêm.")

    return VideoPreflightResponse(
        can_generate=configured and active_inflight == 0,
        provider_configured=configured,
        active_inflight_jobs=active_inflight,
        monthly_budget_usd=app_settings.monthly_budget_usd,
        month_requests_count=month_requests,
        pricing_notice=(
            "Chi phí tạo video API: Chưa xác định tự động (phụ thuộc gói thanh toán Google AI Studio / Veo). "
            "Giới hạn mặc định tối đa 2 take mỗi lượt và không tự động thử lại khi trạng thái yêu cầu trước chưa rõ."
        ),
        warnings=warnings,
    )


def _serialize_take(take: VideoTake, scene_map: dict[str, Scene]) -> VideoTakeResponse:
    sc = scene_map.get(take.scene_id)
    return VideoTakeResponse(
        id=take.id,
        project_id=take.project_id,
        scene_id=take.scene_id,
        scene_code=_scene_code(sc.scene_order) if sc else None,
        scene_title=sc.title if sc else None,
        job_id=take.job_id,
        take_no=take.take_no,
        provider=take.provider,
        model=take.model,
        provider_task_id=take.provider_task_id,
        prompt=take.prompt,
        parameters_json=take.parameters_json or {},
        asset_id=take.asset_id,
        video_url=_asset_url(take.asset_id),
        thumbnail_url=_asset_url(take.thumbnail_asset_id),
        duration_ms=take.duration_ms,
        width=take.width,
        height=take.height,
        fps=take.fps,
        status=take.status,
        is_favorite=take.is_favorite,
        approval_locked=bool(getattr(take, "approval_locked", False)),
        billing_source=str(getattr(take, "billing_source", "SUBSCRIPTION_CREDITS") or "SUBSCRIPTION_CREDITS"),
        reference_asset_ids=list(getattr(take, "reference_asset_ids_json", None) or []),
        error_message=take.error_message,
        notes=take.notes,
        created_at=take.created_at,
        updated_at=take.updated_at,
    )


def get_video_workspace(
    db: Session,
    project_id: str,
    video_provider: VideoGenerationProvider,
) -> VideoWorkspaceResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}

    takes = (
        db.query(VideoTake)
        .filter(VideoTake.project_id == project.id)
        .order_by(VideoTake.created_at.desc())
        .all()
    )
    takes_by_scene: dict[str, list[VideoTake]] = {}
    for t in takes:
        takes_by_scene.setdefault(t.scene_id, []).append(t)

    scene_summaries: list[VideoSceneSummaryItem] = []
    for sc in scenes:
        sc_takes = takes_by_scene.get(sc.id, [])
        selected = next((t for t in sc_takes if t.status == "SELECTED"), None)
        scene_summaries.append(
            VideoSceneSummaryItem(
                id=sc.id,
                scene_order=sc.scene_order,
                scene_code=_scene_code(sc.scene_order),
                title=sc.title,
                duration_sec=sc.duration_sec,
                narration_text=sc.narration_text,
                video_prompt=sc.video_prompt,
                image_prompt=sc.image_prompt,
                selected_image_asset_id=sc.selected_image_asset_id,
                selected_image_url=_asset_url(sc.selected_image_asset_id),
                selected_take_id=selected.id if selected else None,
                takes_count=len(sc_takes),
            )
        )

    return VideoWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        project_aspect_ratio=project.aspect_ratio,
        capabilities=_build_capabilities(db, video_provider),
        preflight=compute_preflight(db, project.id, video_provider),
        scenes=scene_summaries,
        takes=[_serialize_take(t, scene_map) for t in takes],
    )


def _ingest_local_video_as_take(
    db: Session,
    *,
    project: Project,
    scene: Scene,
    video_path: Path,
    original_filename: str,
    provider: str,
    model: str,
    prompt: str,
    parameters_json: dict[str, Any],
    job_id: str | None = None,
    provider_task_id: str | None = None,
    notes: str | None = None,
) -> VideoTake:
    storage_root = ensure_storage_root().resolve()
    project_dir = ensure_project_storage(project.id)

    probe = media_service.probe_video(video_path)
    rel_video = video_path.resolve().relative_to(storage_root).as_posix()
    digest = hashlib.sha256(video_path.read_bytes()).hexdigest()

    video_asset = Asset(
        media_type="VIDEO",
        relative_path=rel_video,
        original_filename=original_filename[:255],
        mime_type="video/mp4",
        size_bytes=video_path.stat().st_size,
        sha256=digest,
        width=probe.width,
        height=probe.height,
        duration_ms=probe.duration_ms,
        metadata_json={
            "project_id": project.id,
            "scene_id": scene.id,
            "provider": provider,
            "model": model,
            "video_codec": probe.video_codec,
            "audio_codec": probe.audio_codec,
            "fps": probe.fps,
        },
    )
    db.add(video_asset)
    db.flush()

    thumb_asset_id: str | None = None
    thumb_dest = (project_dir / "thumbnails" / f"take_{uuid.uuid4().hex[:10]}.jpg").resolve()
    try:
        media_service.extract_thumbnail(video_path, thumb_dest)
        if thumb_dest.exists():
            thumb_asset = Asset(
                media_type="IMAGE",
                relative_path=thumb_dest.relative_to(storage_root).as_posix(),
                original_filename=thumb_dest.name,
                mime_type="image/jpeg",
                size_bytes=thumb_dest.stat().st_size,
                width=probe.width,
                height=probe.height,
                metadata_json={"project_id": project.id, "role": "video_take_thumbnail"},
            )
            db.add(thumb_asset)
            db.flush()
            thumb_asset_id = thumb_asset.id
    except Exception:
        thumb_asset_id = None

    existing_max = (
        db.query(VideoTake.take_no)
        .filter(VideoTake.scene_id == scene.id)
        .order_by(VideoTake.take_no.desc())
        .first()
    )
    next_take_no = (existing_max[0] + 1) if existing_max else 1

    take = VideoTake(
        project_id=project.id,
        scene_id=scene.id,
        job_id=job_id,
        take_no=next_take_no,
        provider=provider,
        model=model,
        provider_task_id=provider_task_id,
        prompt=prompt,
        parameters_json=parameters_json,
        asset_id=video_asset.id,
        thumbnail_asset_id=thumb_asset_id,
        duration_ms=probe.duration_ms,
        width=probe.width,
        height=probe.height,
        fps=probe.fps,
        status="READY",
        is_favorite=False,
        notes=notes,
    )
    db.add(take)
    db.flush()
    return take


def generate_video_takes(
    db: Session,
    project_id: str,
    payload: VideoTakeGenerateRequest,
    video_provider: VideoGenerationProvider,
) -> list[VideoTakeResponse]:
    project = _require_project(db, project_id)
    app_settings = get_app_settings_payload(db)
    if not app_settings.enable_paid_video_api:
        raise ValueError(
            "Video API trả phí (Gemini Veo / Kling) đang tắt theo mặc định để ưu tiên Google Flow Bridge (Google AI Pro Subscription). "
            "Hãy dùng Google Flow Bridge hoặc chủ động bật 'Cho phép gọi Video API trả phí' trong trang Cài đặt."
        )
    if not payload.confirm_cost:
        raise ValueError("Vui lòng xác nhận chi phí (confirm_cost=true) trước khi gọi Video Generation API.")

    preflight = compute_preflight(db, project.id, video_provider, payload.scene_id)
    if preflight.active_inflight_jobs > 0:
        raise ValueError(
            "Đã có tác vụ tạo video đang xử lý cho dự án này. Hãy chờ hoàn tất trước khi gửi thêm yêu cầu."
        )

    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    scene = scene_map.get(payload.scene_id)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")

    spec = video_provider.capability_spec()
    if payload.aspect_ratio not in spec.supported_aspect_ratios:
        raise ValueError(
            f"Tỷ lệ khung hình {payload.aspect_ratio} không được {spec.display_name} hỗ trợ "
            f"(chỉ hỗ trợ: {', '.join(spec.supported_aspect_ratios)})."
        )
    if payload.duration_seconds not in spec.supported_durations_sec:
        raise ValueError(
            f"Thời lượng {payload.duration_seconds}s không được {spec.display_name} hỗ trợ "
            f"(chỉ hỗ trợ: {', '.join(str(d) for d in spec.supported_durations_sec)}s)."
        )
    if payload.resolution not in spec.supported_resolutions:
        raise ValueError(
            f"Độ phân giải {payload.resolution} không được {spec.display_name} hỗ trợ "
            f"(chỉ hỗ trợ: {', '.join(spec.supported_resolutions)})."
        )

    ref_image_path: str | None = None
    if payload.use_scene_image and scene.selected_image_asset_id:
        ref_asset = db.query(Asset).filter(Asset.id == scene.selected_image_asset_id).first()
        if ref_asset:
            try:
                p = resolve_storage_path(ref_asset.relative_path)
                if p.exists():
                    ref_image_path = str(p)
            except ValueError:
                pass

    job = GenerationJob(
        project_id=project.id,
        job_type="VIDEO_TAKE_GENERATION",
        provider=video_provider.capabilities.provider_key,
        model=payload.model,
        input_json={
            "scene_id": scene.id,
            "aspect_ratio": payload.aspect_ratio,
            "duration_seconds": payload.duration_seconds,
            "resolution": payload.resolution,
            "num_takes": payload.num_takes,
            "use_scene_image": bool(ref_image_path),
        },
        status=JobStatus.RUNNING.value,
        progress=10,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="STARTED",
            message=f"Bắt đầu tạo {payload.num_takes} video take cho {_scene_code(scene.scene_order)} qua {spec.display_name}.",
        )
    )
    db.commit()

    def _record_task_id(task_id: str) -> None:
        job.provider_task_id = task_id
        job.status = JobStatus.WAITING_PROVIDER.value
        job.progress = 35
        db.add(JobEvent(job_id=job.id, event_type="PROVIDER_ACCEPTED", message=f"Nhà cung cấp đã tiếp nhận tác vụ: {task_id}"))
        db.commit()

    project_dir = ensure_project_storage(project.id)
    videos_dir = project_dir / "videos"
    videos_dir.mkdir(parents=True, exist_ok=True)

    try:
        result = video_provider.generate_videos(
            prompt=payload.prompt,
            output_dir=str(videos_dir),
            aspect_ratio=payload.aspect_ratio,
            duration_seconds=payload.duration_seconds,
            resolution=payload.resolution,
            num_takes=min(payload.num_takes, spec.max_takes_per_request),
            reference_image_path=ref_image_path,
            negative_prompt=payload.negative_prompt,
            model=payload.model,
            on_task_started=_record_task_id,
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=exc.message))
        db.commit()
        raise

    created_takes: list[VideoTake] = []
    for clip in result.clips:
        clip_path = Path(clip.file_path)
        take = _ingest_local_video_as_take(
            db,
            project=project,
            scene=scene,
            video_path=clip_path,
            original_filename=clip_path.name,
            provider=result.provider,
            model=result.model,
            prompt=payload.prompt.strip(),
            parameters_json={
                "aspect_ratio": payload.aspect_ratio,
                "duration_seconds": payload.duration_seconds,
                "resolution": payload.resolution,
                "used_scene_image": bool(ref_image_path),
            },
            job_id=job.id,
            provider_task_id=clip.provider_task_id or result.provider_task_id,
        )
        take.billing_source = (
            "EXTERNAL_PAID_CREDITS" if result.provider == "kling_video" else "API_BILLING"
        )
        if ref_image_path and scene.selected_image_asset_id:
            take.reference_asset_ids_json = [scene.selected_image_asset_id]
        created_takes.append(take)

    if project.status in (
        ProjectStatus.DRAFT.value,
        ProjectStatus.STORYBOARD_APPROVED.value,
        ProjectStatus.VISUAL_REVIEW.value,
        ProjectStatus.VISUAL_APPROVED.value,
        ProjectStatus.VIDEO_GENERATION.value,
    ):
        project.status = ProjectStatus.TAKE_REVIEW.value
    project.updated_at = _utcnow()

    job.model = result.model
    job.provider_task_id = result.provider_task_id or job.provider_task_id
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = result.usage.to_dict()
    job.output_json = {"take_ids": [t.id for t in created_takes]}
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="SUCCEEDED",
            message=f"Đã tải và lưu {len(created_takes)} take video cho {_scene_code(scene.scene_order)}.",
        )
    )
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=result.provider,
            model=result.model,
            capability=ProviderCapability.VIDEO.value,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            total_tokens=result.usage.total_tokens,
            usage_units_json={
                "videos_generated": len(created_takes),
                "duration_seconds": payload.duration_seconds,
                "resolution": payload.resolution,
            },
            estimated_cost_usd=None,
            actual_cost_usd=None,
            price_source="UNCONFIGURED",
            billing_source=(
                "EXTERNAL_PAID_CREDITS" if result.provider == "kling_video" else "API_BILLING"
            ),
        )
    )
    db.commit()
    db.expire_all()
    take_ids = [t.id for t in created_takes]
    reloaded = db.query(VideoTake).filter(VideoTake.id.in_(take_ids)).order_by(VideoTake.take_no.asc()).all()
    return [_serialize_take(t, scene_map) for t in reloaded]


def export_flow_handoff_bundle(
    db: Session,
    project_id: str,
    scene_id: str,
) -> FlowHandoffExportResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene = next((s for s in scenes if s.id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh để xuất gói Google Flow Handoff.")

    code = _scene_code(scene.scene_order)
    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()

    prompt_text = scene.video_prompt.strip() or scene.image_prompt.strip() or scene.visual_description.strip()
    bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id, ProjectBible.locked.is_(True))
        .all()
    )

    ref_files: list[tuple[str, Path]] = []
    if scene.selected_image_asset_id:
        a = db.query(Asset).filter(Asset.id == scene.selected_image_asset_id).first()
        if a:
            try:
                p = resolve_storage_path(a.relative_path)
                if p.exists():
                    ref_files.append((f"references/scene_{code}_keyframe{p.suffix}", p))
            except ValueError:
                pass

    for b in bibles:
        if b.reference_asset_id:
            a = db.query(Asset).filter(Asset.id == b.reference_asset_id).first()
            if a:
                try:
                    p = resolve_storage_path(a.relative_path)
                    if p.exists():
                        safe_name = sanitize_segment(b.name)[:30]
                        ref_files.append((f"references/bible_{b.bible_type.lower()}_{safe_name}{p.suffix}", p))
                except ValueError:
                    pass

    manifest = {
        "handoff_type": "google_flow_manual_handoff",
        "exported_at_utc": _utcnow().isoformat(),
        "project_id": project.id,
        "project_title": project.title,
        "aspect_ratio": project.aspect_ratio,
        "scene_id": scene.id,
        "scene_code": code,
        "scene_title": scene.title,
        "duration_sec": scene.duration_sec,
        "narration_text": scene.narration_text,
        "visual_description": scene.visual_description,
        "shot_type": scene.shot_type,
        "camera_angle": scene.camera_angle,
        "camera_movement": scene.camera_movement,
        "video_prompt": prompt_text,
        "image_prompt": scene.image_prompt,
        "locked_bibles": [
            {"type": b.bible_type, "name": b.name, "description": b.description} for b in bibles
        ],
        "reference_files": [arc for arc, _ in ref_files],
    }

    brief_md = (
        f"# Google Flow Manual Handoff — {project.title} ({code})\n\n"
        f"- **Phân cảnh**: {code} — {scene.title}\n"
        f"- **Tỷ lệ khung hình**: {project.aspect_ratio}\n"
        f"- **Thời lượng gợi ý**: {scene.duration_sec} giây\n"
        f"- **Cỡ cảnh / Góc máy / Chuyển động**: {scene.shot_type} · {scene.camera_angle} · {scene.camera_movement}\n\n"
        f"## Prompt gợi ý cho Google Flow\n\n```\n{prompt_text}\n```\n\n"
        f"## Lời thoại phân cảnh\n\n{scene.narration_text}\n"
    )

    filename = f"flow_handoff_{code}_{uuid.uuid4().hex[:8]}.zip"
    zip_dest = (project_dir / "source" / filename).resolve()
    zip_dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("handoff_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.writestr("scene_brief.md", brief_md)
        for arc_name, real_path in ref_files:
            zf.write(real_path, arcname=arc_name)

    zip_bytes = zip_dest.read_bytes()
    bundle_asset = Asset(
        media_type="ARCHIVE",
        relative_path=zip_dest.relative_to(storage_root).as_posix(),
        original_filename=filename,
        mime_type="application/zip",
        size_bytes=len(zip_bytes),
        sha256=hashlib.sha256(zip_bytes).hexdigest(),
        metadata_json={"project_id": project.id, "scene_id": scene.id, "role": "google_flow_handoff"},
    )
    db.add(bundle_asset)
    db.commit()

    return FlowHandoffExportResponse(
        project_id=project.id,
        scene_id=scene.id,
        scene_code=code,
        bundle_asset_id=bundle_asset.id,
        download_url=_asset_url(bundle_asset.id) or "",
        filename=filename,
        included_reference_images=len(ref_files),
        prompt_text=prompt_text,
        instructions=[
            "Bước 1: Tải gói ZIP chứa prompt (`scene_brief.md`), metadata và ảnh tham chiếu ở trên.",
            "Bước 2: Mở Google Flow bằng trình duyệt cá nhân của bạn (tài khoản hợp lệ, không dùng tự động hóa scraping).",
            "Bước 3: Tải ảnh tham chiếu + dán prompt vào Google Flow để tạo clip, sau đó tải tệp MP4 về máy.",
            "Bước 4: Quay lại màn hình này và bấm 'Nhập video từ Flow' để gắn clip MP4 vào đúng phân cảnh.",
        ],
    )


def import_flow_take(
    db: Session,
    project_id: str,
    scene_id: str,
    file: UploadFile,
    *,
    prompt_used: str | None = None,
    notes: str | None = None,
    source_model: str | None = None,
) -> VideoTakeResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    scene = scene_map.get(scene_id)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh để nhập video.")

    orig_name = file.filename or "flow_take.mp4"
    ext = Path(orig_name).suffix.lower() or ".mp4"
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError("Chỉ hỗ trợ tệp video MP4, MOV, WebM hoặc MKV.")

    project_dir = ensure_project_storage(project.id)
    dest = (project_dir / "videos" / f"flow_{uuid.uuid4().hex[:10]}{ext}").resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        take = _ingest_local_video_as_take(
            db,
            project=project,
            scene=scene,
            video_path=dest,
            original_filename=orig_name,
            provider="google_flow_handoff",
            model=(source_model or "google-flow-manual-import").strip(),
            prompt=(prompt_used or scene.video_prompt or scene.image_prompt or "").strip(),
            parameters_json={"imported_manually": True, "original_filename": orig_name},
            notes=notes,
        )
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    if project.status in (
        ProjectStatus.DRAFT.value,
        ProjectStatus.STORYBOARD_APPROVED.value,
        ProjectStatus.VISUAL_REVIEW.value,
        ProjectStatus.VISUAL_APPROVED.value,
        ProjectStatus.VIDEO_GENERATION.value,
    ):
        project.status = ProjectStatus.TAKE_REVIEW.value
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(take)
    return _serialize_take(take, scene_map)


def update_video_take(
    db: Session,
    project_id: str,
    take_id: str,
    payload: VideoTakeUpdateRequest,
) -> VideoTakeResponse:
    project = _require_project(db, project_id)
    take = (
        db.query(VideoTake)
        .filter(VideoTake.id == take_id, VideoTake.project_id == project.id)
        .first()
    )
    if not take:
        raise LookupError("Không tìm thấy bản quay (take) yêu cầu.")

    # Handle explicit unlock/lock toggle first
    if payload.approval_locked is not None:
        take.approval_locked = payload.approval_locked

    if take.approval_locked and payload.status in ("REJECTED", "READY"):
        raise ValueError(
            "Clip này đã được duyệt và khóa bảo vệ chống ghi đè. Hãy mở khóa trước khi đổi trạng thái hoặc loại bỏ."
        )

    if payload.is_favorite is not None:
        take.is_favorite = payload.is_favorite
    if payload.notes is not None:
        take.notes = payload.notes.strip()
    if payload.billing_source is not None:
        take.billing_source = payload.billing_source
    if payload.status is not None:
        if payload.status == "SELECTED":
            locked_other = (
                db.query(VideoTake)
                .filter(
                    VideoTake.project_id == project.id,
                    VideoTake.scene_id == take.scene_id,
                    VideoTake.id != take.id,
                    VideoTake.approval_locked.is_(True),
                )
                .first()
            )
            if locked_other:
                raise ValueError(
                    f"Phân cảnh này đang có Take #{locked_other.take_no} đã duyệt & khóa bảo vệ. "
                    "Hãy mở khóa take đó trước khi chuyển sang take khác."
                )
            db.query(VideoTake).filter(
                VideoTake.project_id == project.id,
                VideoTake.scene_id == take.scene_id,
                VideoTake.id != take.id,
                VideoTake.status == "SELECTED",
            ).update({VideoTake.status: "READY"})
        take.status = payload.status
    take.updated_at = _utcnow()
    project.updated_at = _utcnow()
    db.commit()
    db.expire_all()

    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    reloaded = db.query(VideoTake).filter(VideoTake.id == take_id).first()
    assert reloaded is not None
    return _serialize_take(reloaded, scene_map)


def delete_video_take(db: Session, project_id: str, take_id: str) -> None:
    project = _require_project(db, project_id)
    take = (
        db.query(VideoTake)
        .filter(VideoTake.id == take_id, VideoTake.project_id == project.id)
        .first()
    )
    if not take:
        raise LookupError("Không tìm thấy bản quay (take) yêu cầu.")
    if take.approval_locked:
        raise ValueError(
            "Không thể xóa bản quay đã duyệt & khóa bảo vệ. Hãy mở khóa trước nếu bạn chắc chắn muốn xóa."
        )
    db.delete(take)
    project.updated_at = _utcnow()
    db.commit()
