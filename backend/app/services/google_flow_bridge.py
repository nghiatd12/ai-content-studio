from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import uuid
import zipfile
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
    Asset,
    Project,
    ProjectBible,
    ProjectStatus,
    ProviderCapability,
    Scene,
    Storyboard,
    UsageLedger,
    VideoTake,
    VisualCandidate,
)
from app.providers.google_flow_manual import GOOGLE_FLOW_URL
from app.schemas.flow_bridge import (
    FlowBatchImportItemResult,
    FlowBatchImportResponse,
    FlowBridgeWorkspaceResponse,
    FlowCharacterRefItem,
    FlowProjectExportResponse,
    FlowReferenceAssetItem,
    FlowScenePackageExportResponse,
    FlowScenePackagePreview,
    TakeoutArchiveImportResponse,
    TakeoutImportedImageItem,
    TakeoutImportedVideoItem,
    TakeoutUnrecognizedItem,
)
from app.services import media_service
from app.services.system_service import get_app_settings_payload
from app.services.video_take_service import _ingest_local_video_as_take, _serialize_take

VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
METADATA_EXTS = {".json", ".txt", ".md"}
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1500 * 1024 * 1024  # 1.5 GB safety guard

SCENE_NUM_PATTERN = re.compile(r"(?:sc|scene|canh)[\s_\-]*0*(\d+)", re.IGNORECASE)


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
    return sorted(sb.scenes, key=lambda s: s.scene_order) if sb else []


def _compose_flow_prompt(scene: Scene, bibles: list[ProjectBible], aspect_ratio: str) -> str:
    base = scene.video_prompt.strip() or scene.image_prompt.strip() or scene.visual_description.strip() or scene.title
    extras: list[str] = []
    if scene.camera_movement and scene.camera_movement.lower() not in base.lower():
        extras.append(f"Camera: {scene.shot_type}, {scene.camera_angle}, {scene.camera_movement}")
    if scene.lighting and scene.lighting.lower() not in base.lower():
        extras.append(f"Lighting: {scene.lighting}")
    if scene.mood and scene.mood.lower() not in base.lower():
        extras.append(f"Mood: {scene.mood}")

    locked_cues = []
    for b in bibles:
        if b.locked:
            kw = (b.attributes_json or {}).get("prompt_keywords") or b.description
            if kw:
                locked_cues.append(f"{b.name}: {str(kw).strip()[:160]}")
    if locked_cues:
        extras.append("Consistency references: " + " | ".join(locked_cues[:3]))

    extras.append(f"Aspect ratio: {aspect_ratio}, target pacing ~{scene.duration_sec}s.")
    return f"{base}\n" + "\n".join(extras)


def _recommend_flow_model(
    has_keyframe: bool,
    has_char_refs: bool,
    aspect_ratio: str,
    duration_sec: int,
) -> str:
    if has_keyframe and has_char_refs:
        return (
            f"Google Flow (Frames to Video / Ingredients to Video · Veo trên gói Google AI Pro) — "
            f"Tỷ lệ {aspect_ratio}, mục tiêu ~{duration_sec}s, đính kèm khung hình chính + ảnh nhân vật."
        )
    if has_keyframe:
        return (
            f"Google Flow (Frames to Video · Veo trên gói Google AI Pro) — "
            f"Tỷ lệ {aspect_ratio}, dùng ảnh chủ đạo cảnh làm khung mở đầu."
        )
    if has_char_refs:
        return (
            f"Google Flow (Ingredients to Video · Veo trên gói Google AI Pro) — "
            f"Tỷ lệ {aspect_ratio}, đính kèm ảnh tham chiếu nhân vật/bối cảnh."
        )
    return f"Google Flow (Text to Video · Veo trên gói Google AI Pro) — Tỷ lệ {aspect_ratio}, mục tiêu ~{duration_sec}s."


def _build_scene_preview(
    project: Project,
    scene: Scene,
    bibles: list[ProjectBible],
    takes: list[VideoTake],
) -> FlowScenePackagePreview:
    image_refs: list[FlowReferenceAssetItem] = []
    seen_assets: set[str] = set()

    if scene.selected_image_asset_id:
        seen_assets.add(scene.selected_image_asset_id)
        image_refs.append(
            FlowReferenceAssetItem(
                asset_id=scene.selected_image_asset_id,
                label=f"Khung hình chủ đạo {_scene_code(scene.scene_order)}",
                url=_asset_url(scene.selected_image_asset_id) or "",
                kind="SCENE_KEYFRAME",
            )
        )

    char_refs: list[FlowCharacterRefItem] = []
    for b in bibles:
        if b.bible_type == "CHARACTER":
            char_refs.append(
                FlowCharacterRefItem(
                    bible_id=b.id,
                    name=b.name,
                    description=b.description,
                    costume=str((b.attributes_json or {}).get("costume") or ""),
                    locked=b.locked,
                    reference_asset_id=b.reference_asset_id,
                    reference_image_url=_asset_url(b.reference_asset_id),
                )
            )
        elif b.reference_asset_id and b.reference_asset_id not in seen_assets:
            seen_assets.add(b.reference_asset_id)
            image_refs.append(
                FlowReferenceAssetItem(
                    asset_id=b.reference_asset_id,
                    label=f"{b.name} ({b.bible_type})",
                    url=_asset_url(b.reference_asset_id) or "",
                    kind="LOCATION_BIBLE" if b.bible_type == "LOCATION" else "VISUAL_BIBLE",
                )
            )

    sc_takes = [t for t in takes if t.scene_id == scene.id]
    selected = next((t for t in sc_takes if t.status == "SELECTED"), None)
    has_locked = any(t.approval_locked for t in sc_takes)

    return FlowScenePackagePreview(
        scene_id=scene.id,
        scene_order=scene.scene_order,
        scene_code=_scene_code(scene.scene_order),
        scene_title=scene.title,
        duration_sec=scene.duration_sec,
        aspect_ratio=project.aspect_ratio,
        prepared_prompt=_compose_flow_prompt(scene, bibles, project.aspect_ratio),
        narration_text=scene.narration_text,
        camera_notes=" · ".join(p for p in (scene.shot_type, scene.camera_angle, scene.camera_movement, scene.lighting) if p),
        model_recommendation=_recommend_flow_model(
            has_keyframe=bool(scene.selected_image_asset_id),
            has_char_refs=any(c.reference_asset_id for c in char_refs),
            aspect_ratio=project.aspect_ratio,
            duration_sec=scene.duration_sec,
        ),
        image_references=image_refs,
        character_references=char_refs,
        takes_count=len(sc_takes),
        selected_take_id=selected.id if selected else None,
        has_locked_approved_take=has_locked,
    )


def get_flow_bridge_workspace(db: Session, project_id: str) -> FlowBridgeWorkspaceResponse:
    project = _require_project(db, project_id)
    app_settings = get_app_settings_payload(db)
    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    bibles = (
        db.query(ProjectBible)
        .filter(ProjectBible.project_id == project.id)
        .order_by(ProjectBible.bible_type.asc(), ProjectBible.created_at.asc())
        .all()
    )
    takes = (
        db.query(VideoTake)
        .filter(VideoTake.project_id == project.id)
        .order_by(VideoTake.created_at.desc())
        .all()
    )

    previews = [_build_scene_preview(project, sc, bibles, takes) for sc in scenes]
    sub_count = sum(1 for t in takes if t.billing_source == "SUBSCRIPTION_CREDITS")
    api_count = sum(1 for t in takes if t.billing_source == "API_BILLING")

    return FlowBridgeWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        project_aspect_ratio=project.aspect_ratio,
        flow_url=GOOGLE_FLOW_URL,
        default_provider_key=(
            "google_flow_manual" if app_settings.prefer_google_flow_subscription else "google_veo"
        ),
        prefer_google_flow_subscription=app_settings.prefer_google_flow_subscription,
        enable_paid_video_api=app_settings.enable_paid_video_api,
        subscription_takes_count=sub_count,
        api_takes_count=api_count,
        scenes=previews,
        takes=[_serialize_take(t, scene_map) for t in takes],
        limitation_notice=(
            "Google Flow không có public API để tiêu thụ credit gói Google AI Pro từ ứng dụng ngoài. "
            "Google Flow Bridge hoạt động an toàn theo mô hình Human-in-the-loop (không browser automation, không cookie injection): "
            "Xuất gói tài nguyên → Mở Google Flow bằng tài khoản Pro cá nhân → Tải clip về → Nhập lại vào dự án (0 USD phí API)."
        ),
    )


def _collect_reference_disk_files(
    db: Session,
    preview: FlowScenePackagePreview,
    prefix: str = "",
) -> list[tuple[str, Path]]:
    files: list[tuple[str, Path]] = []
    seen_ids: set[str] = set()

    for ref in preview.image_references:
        if ref.asset_id in seen_ids:
            continue
        asset = db.query(Asset).filter(Asset.id == ref.asset_id).first()
        if not asset:
            continue
        try:
            p = resolve_storage_path(asset.relative_path)
        except ValueError:
            continue
        if p.exists() and p.is_file():
            seen_ids.add(ref.asset_id)
            slug = sanitize_segment(ref.label)[:36]
            files.append((f"{prefix}references/img_{slug}{p.suffix}", p))

    for ch in preview.character_references:
        if not ch.reference_asset_id or ch.reference_asset_id in seen_ids:
            continue
        asset = db.query(Asset).filter(Asset.id == ch.reference_asset_id).first()
        if not asset:
            continue
        try:
            p = resolve_storage_path(asset.relative_path)
        except ValueError:
            continue
        if p.exists() and p.is_file():
            seen_ids.add(ch.reference_asset_id)
            slug = sanitize_segment(ch.name)[:36]
            files.append((f"{prefix}references/char_{slug}{p.suffix}", p))

    return files


def export_scene_flow_package(
    db: Session,
    project_id: str,
    scene_id: str,
) -> FlowScenePackageExportResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene = next((s for s in scenes if s.id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh để xuất gói Google Flow.")

    bibles = db.query(ProjectBible).filter(ProjectBible.project_id == project.id).all()
    takes = db.query(VideoTake).filter(VideoTake.project_id == project.id).all()
    preview = _build_scene_preview(project, scene, bibles, takes)
    disk_refs = _collect_reference_disk_files(db, preview)

    manifest = {
        "package_type": "google_flow_scene_package",
        "format_version": 2,
        "exported_at_utc": _utcnow().isoformat(),
        "billing_source": "SUBSCRIPTION_CREDITS",
        "google_flow_url": GOOGLE_FLOW_URL,
        "project_id": project.id,
        "project_title": project.title,
        "scene_id": scene.id,
        "scene_code": preview.scene_code,
        "scene_title": preview.scene_title,
        "aspect_ratio": preview.aspect_ratio,
        "duration_sec": preview.duration_sec,
        "model_recommendation": preview.model_recommendation,
        "prepared_prompt": preview.prepared_prompt,
        "narration_text": preview.narration_text,
        "camera_notes": preview.camera_notes,
        "characters": [c.model_dump() for c in preview.character_references],
        "reference_files": [arc for arc, _ in disk_refs],
    }

    guide_md = (
        f"# Google Flow Generation Package — {project.title} ({preview.scene_code})\n\n"
        f"- **Link Google Flow**: {GOOGLE_FLOW_URL}\n"
        f"- **Phân cảnh**: {preview.scene_code} — {preview.scene_title}\n"
        f"- **Tỷ lệ khung hình**: {preview.aspect_ratio} | **Thời lượng mục tiêu**: {preview.duration_sec}s\n"
        f"- **Gợi ý chế độ / model**: {preview.model_recommendation}\n"
        f"- **Nguồn chi phí**: Google AI Pro Subscription Credits (0 USD phí API)\n\n"
        f"## Prompt sẵn sàng sao chép (`FLOW_PROMPT.txt`)\n\n```\n{preview.prepared_prompt}\n```\n\n"
        f"## Lời thoại phân cảnh\n\n{preview.narration_text or '(Không có lời thoại)'}\n"
    )

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    filename = f"flow_package_{preview.scene_code}_{uuid.uuid4().hex[:8]}.zip"
    zip_dest = (project_dir / "source" / filename).resolve()
    zip_dest.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("flow_package_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.writestr("FLOW_PROMPT.txt", preview.prepared_prompt)
        zf.writestr("SCENE_GUIDE.md", guide_md)
        for arc_name, real_path in disk_refs:
            zf.write(real_path, arcname=arc_name)

    raw = zip_dest.read_bytes()
    bundle_asset = Asset(
        media_type="ARCHIVE",
        relative_path=zip_dest.relative_to(storage_root).as_posix(),
        original_filename=filename,
        mime_type="application/zip",
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        metadata_json={"project_id": project.id, "scene_id": scene.id, "role": "google_flow_scene_package"},
    )
    db.add(bundle_asset)
    db.commit()

    return FlowScenePackageExportResponse(
        project_id=project.id,
        scene_id=scene.id,
        scene_code=preview.scene_code,
        bundle_asset_id=bundle_asset.id,
        download_url=_asset_url(bundle_asset.id) or "",
        filename=filename,
        flow_url=GOOGLE_FLOW_URL,
        prepared_prompt=preview.prepared_prompt,
        aspect_ratio=preview.aspect_ratio,
        duration_sec=preview.duration_sec,
        model_recommendation=preview.model_recommendation,
        included_image_refs=len(preview.image_references),
        included_character_refs=len(preview.character_references),
        instructions=[
            f"Bước 1: Sao chép prompt (hoặc tải gói {filename} gồm FLOW_PROMPT.txt + ảnh tham chiếu).",
            f"Bước 2: Mở Google Flow tại {GOOGLE_FLOW_URL} bằng tài khoản Google AI Pro cá nhân của bạn.",
            f"Bước 3: Chọn chế độ gợi ý ({preview.model_recommendation}), dán prompt và tải ảnh tham chiếu nếu có.",
            f"Bước 4: Tải clip MP4 đã tạo về máy (gợi ý đặt tên chứa '{preview.scene_code}' để tự động khớp cảnh) rồi nhập lại tại mục Nhập Video ở bên dưới.",
        ],
    )


def export_project_flow_package(db: Session, project_id: str) -> FlowProjectExportResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    if not scenes:
        raise ValueError("Dự án chưa có phân cảnh nào để xuất trọn bộ gói Google Flow.")

    bibles = db.query(ProjectBible).filter(ProjectBible.project_id == project.id).all()
    takes = db.query(VideoTake).filter(VideoTake.project_id == project.id).all()

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    filename = f"flow_project_{sanitize_segment(project.title)[:28]}_{uuid.uuid4().hex[:6]}.zip"
    zip_dest = (project_dir / "source" / filename).resolve()
    zip_dest.parent.mkdir(parents=True, exist_ok=True)

    scene_manifests: list[dict[str, Any]] = []
    guide_lines = [
        f"# Trọn bộ Google Flow Generation Package — {project.title}",
        "",
        f"- **Google Flow URL**: {GOOGLE_FLOW_URL}",
        f"- **Tỷ lệ khung hình**: {project.aspect_ratio}",
        f"- **Tổng số phân cảnh**: {len(scenes)}",
        "- **Chi phí API**: 0 USD (sử dụng Google AI Pro Subscription Credits trên trình duyệt cá nhân)",
        "",
    ]

    total_refs = 0
    with zipfile.ZipFile(zip_dest, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for sc in scenes:
            preview = _build_scene_preview(project, sc, bibles, takes)
            folder = f"{preview.scene_code}/"
            refs = _collect_reference_disk_files(db, preview, prefix=folder)
            total_refs += len(refs)

            sc_meta = {
                "scene_id": sc.id,
                "scene_code": preview.scene_code,
                "scene_title": preview.scene_title,
                "aspect_ratio": preview.aspect_ratio,
                "duration_sec": preview.duration_sec,
                "model_recommendation": preview.model_recommendation,
                "prepared_prompt": preview.prepared_prompt,
                "narration_text": preview.narration_text,
                "reference_files": [arc for arc, _ in refs],
            }
            scene_manifests.append(sc_meta)
            zf.writestr(f"{folder}FLOW_PROMPT.txt", preview.prepared_prompt)
            zf.writestr(f"{folder}scene_metadata.json", json.dumps(sc_meta, ensure_ascii=False, indent=2))
            for arc_name, real_path in refs:
                zf.write(real_path, arcname=arc_name)

            guide_lines.extend(
                [
                    f"## {preview.scene_code} — {preview.scene_title} ({preview.duration_sec}s)",
                    f"- **Gợi ý**: {preview.model_recommendation}",
                    "```",
                    preview.prepared_prompt,
                    "```",
                    "",
                ]
            )

        master = {
            "package_type": "google_flow_project_package",
            "format_version": 2,
            "exported_at_utc": _utcnow().isoformat(),
            "google_flow_url": GOOGLE_FLOW_URL,
            "project_id": project.id,
            "project_title": project.title,
            "aspect_ratio": project.aspect_ratio,
            "scenes": scene_manifests,
        }
        zf.writestr("project_flow_manifest.json", json.dumps(master, ensure_ascii=False, indent=2))
        zf.writestr("PROJECT_FLOW_GUIDE.md", "\n".join(guide_lines))

    raw = zip_dest.read_bytes()
    bundle_asset = Asset(
        media_type="ARCHIVE",
        relative_path=zip_dest.relative_to(storage_root).as_posix(),
        original_filename=filename,
        mime_type="application/zip",
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        metadata_json={"project_id": project.id, "role": "google_flow_project_package"},
    )
    db.add(bundle_asset)
    db.commit()

    return FlowProjectExportResponse(
        project_id=project.id,
        project_title=project.title,
        bundle_asset_id=bundle_asset.id,
        download_url=_asset_url(bundle_asset.id) or "",
        filename=filename,
        flow_url=GOOGLE_FLOW_URL,
        scenes_exported=len(scenes),
        total_reference_files=total_refs,
        instructions=[
            f"Giải nén {filename} — mỗi phân cảnh nằm gọn trong thư mục SC-01/, SC-02/... kèm FLOW_PROMPT.txt và ảnh tham chiếu.",
            f"Mở {GOOGLE_FLOW_URL} bằng tài khoản Google AI Pro và tạo video bằng subscription credits.",
            "Tải toàn bộ video MP4 về (hoặc xuất Google Takeout ZIP) rồi nhập hàng loạt vào AI Content Studio.",
            "Chọn take tốt nhất cho từng cảnh và bấm Render FFmpeg để xuất video hoàn chỉnh.",
        ],
    )


def _resolve_scene_for_filename(
    filename: str,
    scenes: list[Scene],
    explicit_scene_id: str | None,
    metadata_scene_hint: str | None = None,
) -> tuple[Scene | None, str]:
    if not scenes:
        return None, "Dự án chưa có phân cảnh nào."
    scene_by_id = {s.id: s for s in scenes}
    scene_by_order = {s.scene_order: s for s in scenes}

    if metadata_scene_hint:
        if metadata_scene_hint in scene_by_id:
            return scene_by_id[metadata_scene_hint], f"Khớp từ metadata scene_id ({metadata_scene_hint})"
        m = SCENE_NUM_PATTERN.search(metadata_scene_hint)
        if m:
            num = int(m.group(1))
            if num in scene_by_order:
                return scene_by_order[num], f"Khớp từ metadata ({_scene_code(num)})"

    if explicit_scene_id and explicit_scene_id in scene_by_id:
        return scene_by_id[explicit_scene_id], "Gắn trực tiếp vào phân cảnh người dùng chọn"

    m = SCENE_NUM_PATTERN.search(filename)
    if m:
        num = int(m.group(1))
        if num in scene_by_order:
            return scene_by_order[num], f"Tự động khớp tên tệp với {_scene_code(num)}"

    return scenes[0], f"Mặc định gắn vào phân cảnh đầu tiên ({_scene_code(scenes[0].scene_order)})"


def _record_subscription_usage_ledger(
    db: Session,
    *,
    project_id: str,
    provider: str,
    model: str,
    billing_source: str,
    clips_count: int,
) -> None:
    """Record manual Flow usage distinctly from API billing (0 USD API cost)."""
    db.add(
        UsageLedger(
            job_id=None,
            project_id=project_id,
            provider=provider,
            model=model,
            capability=ProviderCapability.VIDEO.value,
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
            usage_units_json={"imported_clips": clips_count},
            estimated_cost_usd=0.0 if billing_source == "SUBSCRIPTION_CREDITS" else None,
            actual_cost_usd=0.0 if billing_source == "SUBSCRIPTION_CREDITS" else None,
            currency="USD",
            price_source=(
                "GOOGLE_AI_PRO_SUBSCRIPTION"
                if billing_source == "SUBSCRIPTION_CREDITS"
                else "EXTERNAL_PAID_CREDITS"
            ),
            billing_source=billing_source,
        )
    )


def import_flow_videos_batch(
    db: Session,
    project_id: str,
    files: list[UploadFile],
    *,
    scene_id: str | None = None,
    prompt_used: str | None = None,
    source_model: str | None = None,
    billing_source: str = "SUBSCRIPTION_CREDITS",
    reference_asset_ids: list[str] | None = None,
    notes: str | None = None,
) -> FlowBatchImportResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    if not scenes:
        raise ValueError("Dự án chưa có phân cảnh nào. Hãy tạo ít nhất 1 phân cảnh trước khi nhập video.")
    if not files:
        raise ValueError("Chưa chọn tệp video MP4 nào để nhập.")

    safe_billing = (
        billing_source
        if billing_source in ("SUBSCRIPTION_CREDITS", "API_BILLING", "EXTERNAL_PAID_CREDITS")
        else "SUBSCRIPTION_CREDITS"
    )
    scene_map = {s.id: s for s in scenes}
    preserved_approved = (
        db.query(VideoTake)
        .filter(
            VideoTake.project_id == project.id,
            (VideoTake.status == "SELECTED") | (VideoTake.approval_locked.is_(True)),
        )
        .count()
    )

    project_dir = ensure_project_storage(project.id)
    results: list[FlowBatchImportItemResult] = []
    imported_count = 0
    failed_count = 0

    for upload in files:
        orig_name = upload.filename or "flow_clip.mp4"
        ext = Path(orig_name).suffix.lower() or ".mp4"
        if ext not in VIDEO_EXTS:
            failed_count += 1
            results.append(
                FlowBatchImportItemResult(
                    filename=orig_name,
                    ok=False,
                    error="Định dạng không hỗ trợ (chỉ nhận MP4, MOV, WebM, MKV).",
                )
            )
            continue

        target_scene, reason = _resolve_scene_for_filename(orig_name, scenes, scene_id)
        if not target_scene:
            failed_count += 1
            results.append(FlowBatchImportItemResult(filename=orig_name, ok=False, error=reason))
            continue

        dest = (project_dir / "videos" / f"flow_{uuid.uuid4().hex[:10]}{ext}").resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as out_f:
            shutil.copyfileobj(upload.file, out_f)

        try:
            ref_ids = list(reference_asset_ids or [])
            if not ref_ids and target_scene.selected_image_asset_id:
                ref_ids = [target_scene.selected_image_asset_id]

            take = _ingest_local_video_as_take(
                db,
                project=project,
                scene=target_scene,
                video_path=dest,
                original_filename=orig_name,
                provider="google_flow_manual",
                model=(source_model or "google-flow-veo-subscription").strip(),
                prompt=(prompt_used or target_scene.video_prompt or target_scene.image_prompt or "").strip(),
                parameters_json={
                    "imported_manually": True,
                    "original_filename": orig_name,
                    "billing_source": safe_billing,
                    "mapping_reason": reason,
                },
                notes=notes or "Nhập từ Google Flow (Google AI Pro Subscription)",
            )
            # Newly imported clip ALWAYS starts as READY & unlocked -> NEVER overwrites approved/selected clips!
            take.billing_source = safe_billing
            take.approval_locked = False
            take.reference_asset_ids_json = ref_ids
            db.flush()

            imported_count += 1
            results.append(
                FlowBatchImportItemResult(
                    filename=orig_name,
                    ok=True,
                    scene_id=target_scene.id,
                    scene_code=_scene_code(target_scene.scene_order),
                    take=_serialize_take(take, scene_map),
                    mapping_reason=reason,
                )
            )
        except Exception as exc:
            dest.unlink(missing_ok=True)
            failed_count += 1
            results.append(
                FlowBatchImportItemResult(
                    filename=orig_name,
                    ok=False,
                    scene_id=target_scene.id,
                    scene_code=_scene_code(target_scene.scene_order),
                    error=str(exc),
                )
            )

    if imported_count > 0:
        _record_subscription_usage_ledger(
            db,
            project_id=project.id,
            provider="google_flow_manual",
            model=(source_model or "google-flow-veo-subscription").strip(),
            billing_source=safe_billing,
            clips_count=imported_count,
        )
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

    return FlowBatchImportResponse(
        project_id=project.id,
        billing_source=safe_billing,
        imported_count=imported_count,
        failed_count=failed_count,
        preserved_approved_takes=preserved_approved,
        results=results,
    )


# ==================== Adaptive Google Takeout / Flow ZIP Archive Parser ====================


def _extract_fields_recursive(obj: Any, found: dict[str, Any]) -> None:
    """Schema-agnostic extractor for Takeout / Flow JSON metadata sidecars."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            low = str(k).lower()
            if isinstance(v, str) and v.strip():
                if not found.get("prompt") and low in (
                    "prompt",
                    "prepared_prompt",
                    "video_prompt",
                    "image_prompt",
                    "text_prompt",
                    "textprompt",
                    "generationprompt",
                    "generation_prompt",
                    "user_prompt",
                    "caption",
                ):
                    found["prompt"] = v.strip()
                elif not found.get("model") and low in (
                    "model",
                    "model_name",
                    "modelname",
                    "model_id",
                    "modelid",
                    "model_recommendation",
                ):
                    found["model"] = v.strip()
                elif not found.get("scene_hint") and low in (
                    "scene_code",
                    "scenecode",
                    "scene_id",
                    "sceneid",
                    "scene",
                    "scene_title",
                ):
                    found["scene_hint"] = v.strip()
                elif not found.get("aspect_ratio") and low in ("aspect_ratio", "aspectratio"):
                    found["aspect_ratio"] = v.strip()
                elif low in ("filename", "file_name", "media_file", "title") and not found.get("target_file"):
                    found["target_file"] = Path(v.strip()).stem.lower()
            elif low in ("characters", "character_names", "locked_bibles") and isinstance(v, list):
                names = []
                for item in v:
                    if isinstance(item, str) and item.strip():
                        names.append(item.strip())
                    elif isinstance(item, dict) and item.get("name"):
                        names.append(str(item["name"]).strip())
                if names:
                    found.setdefault("characters", []).extend(names)
            elif isinstance(v, (dict, list)):
                _extract_fields_recursive(v, found)
    elif isinstance(obj, list):
        for item in obj:
            _extract_fields_recursive(item, found)


def import_takeout_archive(
    db: Session,
    project_id: str,
    file: UploadFile,
    *,
    default_scene_id: str | None = None,
    billing_source: str = "SUBSCRIPTION_CREDITS",
) -> TakeoutArchiveImportResponse:
    """Adaptive parser for Google Takeout or Flow ZIP archives.

    Does NOT assume a fixed folder structure: walks all archive members, discovers JSON/TXT
    metadata sidecars flexibly, imports videos & images safely, maps to scenes/characters,
    and explicitly reports any unrecognized archive entries.
    """
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    bibles = db.query(ProjectBible).filter(ProjectBible.project_id == project.id).all()
    char_bibles = [b for b in bibles if b.bible_type == "CHARACTER"]

    archive_name = file.filename or "takeout_flow.zip"
    if not archive_name.lower().endswith(".zip"):
        raise ValueError("Chỉ hỗ trợ tệp nén định dạng .zip (Google Takeout / Flow archive).")

    raw_zip = file.file.read()
    if not raw_zip:
        raise ValueError("Tệp ZIP rỗng.")

    safe_billing = (
        billing_source
        if billing_source in ("SUBSCRIPTION_CREDITS", "API_BILLING", "EXTERNAL_PAID_CREDITS")
        else "SUBSCRIPTION_CREDITS"
    )

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()

    imported_videos: list[TakeoutImportedVideoItem] = []
    imported_images: list[TakeoutImportedImageItem] = []
    unrecognized: list[TakeoutUnrecognizedItem] = []
    warnings: list[str] = []

    meta_by_stem: dict[str, dict[str, Any]] = {}
    meta_by_folder: dict[str, dict[str, Any]] = {}
    metadata_files_parsed = 0

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_zip), "r")
    except zipfile.BadZipFile as exc:
        raise ValueError("Tệp ZIP bị hỏng hoặc không phải tệp nén hợp lệ.") from exc

    with zf:
        infos = zf.infolist()
        total_uncompressed = sum(i.file_size for i in infos)
        if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
            raise ValueError("Dung lượng giải nén vượt giới hạn an toàn 1.5 GB.")

        # Phase 1: Parse all metadata JSON/TXT files across arbitrary archive layouts
        for info in infos:
            if info.is_dir():
                continue
            member_path = Path(info.filename)
            if ".." in member_path.parts:
                unrecognized.append(
                    TakeoutUnrecognizedItem(archive_path=info.filename, reason="Đường dẫn không an toàn (path traversal).")
                )
                continue
            ext = member_path.suffix.lower()
            if ext not in METADATA_EXTS:
                continue
            try:
                text = zf.read(info).decode("utf-8", errors="ignore").strip()
            except Exception:
                continue
            if not text:
                continue

            parsed_meta: dict[str, Any] = {}
            if ext == ".json":
                try:
                    data = json.loads(text)
                    _extract_fields_recursive(data, parsed_meta)
                except json.JSONDecodeError:
                    unrecognized.append(
                        TakeoutUnrecognizedItem(archive_path=info.filename, reason="Tệp JSON lỗi cú pháp.")
                    )
                    continue
            else:
                # Plain text / prompt sidecar (e.g. FLOW_PROMPT.txt or Takeout notes)
                if len(text) <= 4000:
                    parsed_meta["prompt"] = text

            if parsed_meta:
                metadata_files_parsed += 1
                # Handle double extensions like clip01.mp4.json -> stem 'clip01'
                stem_clean = member_path.stem.lower()
                if "." in stem_clean:
                    stem_clean = Path(stem_clean).stem.lower()
                meta_by_stem[stem_clean] = {**meta_by_stem.get(stem_clean, {}), **parsed_meta}
                if parsed_meta.get("target_file"):
                    tkey = str(parsed_meta["target_file"])
                    meta_by_stem[tkey] = {**meta_by_stem.get(tkey, {}), **parsed_meta}
                folder_key = member_path.parent.as_posix().lower()
                meta_by_folder[folder_key] = {**meta_by_folder.get(folder_key, {}), **parsed_meta}

        if metadata_files_parsed == 0:
            warnings.append(
                "Không tìm thấy tệp metadata (.json/.txt) nào trong archive; hệ thống khớp cảnh theo tên tệp và phân cảnh mặc định."
            )

        # Phase 2: Import videos & images and report unrecognized files
        for info in infos:
            if info.is_dir():
                continue
            member_path = Path(info.filename)
            if ".." in member_path.parts or member_path.name.startswith(".") or "__MACOSX" in member_path.parts:
                continue
            ext = member_path.suffix.lower()
            if ext in METADATA_EXTS:
                continue

            stem_key = member_path.stem.lower()
            folder_key = member_path.parent.as_posix().lower()
            meta = {**meta_by_folder.get(folder_key, {}), **meta_by_stem.get(stem_key, {})}
            extracted_prompt = meta.get("prompt")
            extracted_model = meta.get("model")
            scene_hint = meta.get("scene_hint") or (
                member_path.parent.name if SCENE_NUM_PATTERN.search(member_path.parent.name) else None
            )

            if ext in VIDEO_EXTS:
                if not scenes:
                    unrecognized.append(
                        TakeoutUnrecognizedItem(
                            archive_path=info.filename,
                            reason="Dự án chưa có phân cảnh nào để gắn video.",
                        )
                    )
                    continue
                target_scene, reason = _resolve_scene_for_filename(
                    member_path.name,
                    scenes,
                    default_scene_id,
                    metadata_scene_hint=scene_hint,
                )
                assert target_scene is not None
                dest = (project_dir / "videos" / f"takeout_{uuid.uuid4().hex[:10]}{ext}").resolve()
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(info))
                try:
                    take = _ingest_local_video_as_take(
                        db,
                        project=project,
                        scene=target_scene,
                        video_path=dest,
                        original_filename=member_path.name,
                        provider="google_flow_manual",
                        model=str(extracted_model or "google-flow-takeout-import")[:128],
                        prompt=str(extracted_prompt or target_scene.video_prompt or "").strip(),
                        parameters_json={
                            "imported_from_takeout_archive": archive_name,
                            "archive_path": info.filename,
                            "extracted_metadata": meta,
                            "billing_source": safe_billing,
                        },
                        notes=f"Nhập từ archive {archive_name} ({info.filename})",
                    )
                    take.billing_source = safe_billing
                    take.approval_locked = False
                    if target_scene.selected_image_asset_id:
                        take.reference_asset_ids_json = [target_scene.selected_image_asset_id]
                    db.flush()
                    imported_videos.append(
                        TakeoutImportedVideoItem(
                            archive_path=info.filename,
                            scene_id=target_scene.id,
                            scene_code=_scene_code(target_scene.scene_order),
                            take=_serialize_take(take, scene_map),
                            extracted_prompt=extracted_prompt,
                            extracted_model=extracted_model,
                            mapping_reason=reason,
                        )
                    )
                except Exception as exc:
                    dest.unlink(missing_ok=True)
                    unrecognized.append(
                        TakeoutUnrecognizedItem(
                            archive_path=info.filename,
                            reason=f"Không thể đọc tệp video bằng FFprobe: {exc}",
                        )
                    )

            elif ext in IMAGE_EXTS:
                raw_img = zf.read(info)
                try:
                    with Image.open(io.BytesIO(raw_img)) as pil_img:
                        w, h = pil_img.size
                        fmt = (pil_img.format or "PNG").upper()
                except Exception:
                    unrecognized.append(
                        TakeoutUnrecognizedItem(
                            archive_path=info.filename,
                            reason="Tệp ảnh hỏng hoặc không mở được bằng Pillow.",
                        )
                    )
                    continue

                mime_map = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
                dest = (
                    project_dir
                    / "references"
                    / f"takeout_{uuid.uuid4().hex[:10]}_{sanitize_segment(member_path.stem)[:32]}{ext}"
                ).resolve()
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw_img)

                matched_char_name: str | None = None
                meta_chars = [str(c).lower() for c in (meta.get("characters") or [])]
                for ch in char_bibles:
                    if ch.name.lower() in member_path.name.lower() or ch.name.lower() in meta_chars:
                        matched_char_name = ch.name
                        break

                asset = Asset(
                    media_type="IMAGE",
                    relative_path=dest.relative_to(storage_root).as_posix(),
                    original_filename=member_path.name[:255],
                    mime_type=mime_map.get(fmt, "image/png"),
                    size_bytes=len(raw_img),
                    sha256=hashlib.sha256(raw_img).hexdigest(),
                    width=w,
                    height=h,
                    metadata_json={
                        "project_id": project.id,
                        "role": "takeout_flow_image",
                        "label": member_path.stem,
                        "archive_path": info.filename,
                        "extracted_prompt": extracted_prompt,
                        "matched_character": matched_char_name,
                    },
                )
                db.add(asset)
                db.flush()

                # Also expose as VisualCandidate if it has generation prompt metadata
                if extracted_prompt:
                    target_sc, _ = _resolve_scene_for_filename(
                        member_path.name, scenes, default_scene_id, metadata_scene_hint=scene_hint
                    )
                    db.add(
                        VisualCandidate(
                            project_id=project.id,
                            scene_id=target_sc.id if target_sc else None,
                            asset_id=asset.id,
                            provider="google_flow_manual",
                            model=str(extracted_model or "google-flow-takeout-image")[:128],
                            prompt=str(extracted_prompt),
                            parameters_json={
                                "imported_from_takeout_archive": archive_name,
                                "billing_source": safe_billing,
                            },
                            reference_asset_ids_json=[],
                            status="CANDIDATE",
                            is_favorite=False,
                        )
                    )

                imported_images.append(
                    TakeoutImportedImageItem(
                        archive_path=info.filename,
                        asset_id=asset.id,
                        asset_url=_asset_url(asset.id) or "",
                        label=member_path.stem,
                        width=w,
                        height=h,
                        extracted_prompt=extracted_prompt,
                        matched_character=matched_char_name,
                    )
                )

            else:
                unrecognized.append(
                    TakeoutUnrecognizedItem(
                        archive_path=info.filename,
                        reason=f"Định dạng tệp '{ext or '(không đuôi)'}' không phải video, ảnh hay metadata được hỗ trợ.",
                    )
                )

    if imported_videos:
        _record_subscription_usage_ledger(
            db,
            project_id=project.id,
            provider="google_flow_manual",
            model="google-flow-takeout-import",
            billing_source=safe_billing,
            clips_count=len(imported_videos),
        )
        if project.status in (
            ProjectStatus.DRAFT.value,
            ProjectStatus.STORYBOARD_APPROVED.value,
            ProjectStatus.VISUAL_REVIEW.value,
            ProjectStatus.VISUAL_APPROVED.value,
        ):
            project.status = ProjectStatus.TAKE_REVIEW.value
    project.updated_at = _utcnow()
    db.commit()

    return TakeoutArchiveImportResponse(
        project_id=project.id,
        archive_filename=archive_name,
        billing_source=safe_billing,
        imported_videos=imported_videos,
        imported_images=imported_images,
        unrecognized_entries=unrecognized,
        metadata_files_parsed=metadata_files_parsed,
        warnings=warnings,
        created_at=_utcnow(),
    )
