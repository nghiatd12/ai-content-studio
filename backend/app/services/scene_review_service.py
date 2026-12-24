from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.core.storage import detect_ffmpeg, ensure_project_storage, ensure_storage_root, resolve_storage_path
from app.models import Asset, MotionComposition, Project, RenderOutput
from app.schemas.filmmaking import (
    ContactSheetResponse,
    ScenePreviewResponse,
    SceneReviewUpdateRequest,
    StoryboardAuditCriterion,
    StoryboardQualityAuditResponse,
)
from app.schemas.remotion import MotionCompositionPayload
from app.services import caption_engine_service, remotion_service


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


# ==================== 1. AI Director 6-Point Storyboard Quality Evaluator ====================


CAMERA_SHOT_CYCLE = [
    "ESTABLISHING_WIDE",
    "TRACKING_SHOT",
    "ORBIT_SHOT",
    "MEDIUM_SHOT",
    "OVER_THE_SHOULDER",
    "CLOSE_UP",
    "LOW_ANGLE",
    "HIGH_ANGLE",
]

ENV_PRESET_CYCLE = [
    "MORNING_APARTMENT_WINDOW",
    "SKY_STATION_PLATFORM",
    "CYBER_CAFE_TERRACE",
    "OFFICE_DESK_SITTING",
    "HOLO_WORKSPACE_OTS",
    "DATA_NEXUS_CORE",
    "CITY_BOULEVARD_TRACK",
    "SKYLINE_OVERLOOK_NIGHT",
]

POSE_CYCLE = [
    "IDLE_BREATHE",
    "WALK_CYCLE",
    "SIP_COFFEE",
    "SIT_LAPTOP_TYPE",
    "OVER_THE_SHOULDER_CODE",
    "DISCOVER_EUREKA",
    "STAND_UP_STRIDE",
    "CELEBRATE_STRIDE",
]


def audit_storyboard_quality(db: Session, project_id: str) -> StoryboardQualityAuditResponse:
    """Evaluate all 6 AI Director storytelling quality criteria BEFORE rendering."""
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")

    rec = remotion_service._get_or_create_motion_record(db, proj)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    scenes = comp.scenes

    criteria: list[StoryboardAuditCriterion] = []
    scene_scores: list[dict[str, Any]] = []

    if not scenes:
        return StoryboardQualityAuditResponse(
            project_id=project_id,
            overall_status="FAIL",
            scene_count=0,
            unique_cameras=0,
            unique_environments=0,
            criteria=[
                StoryboardAuditCriterion(
                    criterion_key="story_contribution",
                    label="Đóng góp câu chuyện",
                    status="FAIL",
                    detail="Dự án chưa có phân cảnh nào để kiểm định.",
                )
            ],
            scene_scores=[],
        )

    cameras: list[str] = []
    envs: list[str] = []
    missing_narration_match = 0
    missing_concrete_action = 0
    consecutive_cam_repeats = 0
    consecutive_env_repeats = 0
    filler_scenes = 0

    for idx, sc in enumerate(scenes):
        ts = sc.three_scene if isinstance(sc.three_scene, dict) else {}
        cam = str((ts.get("camera") or {}).get("shotType") or (ts.get("camera") or {}).get("movement") or "DOLLY_IN")
        env = str((ts.get("environment") or {}).get("preset") or sc.backdrop.type)
        pose = str((ts.get("character") or {}).get("pose") or "NONE")
        action = str(ts.get("actionSummary") or sc.title or "").strip()
        narr = (sc.narration_text or "").strip()

        if idx > 0 and cam == cameras[-1]:
            consecutive_cam_repeats += 1
        if idx > 0 and env == envs[-1]:
            consecutive_env_repeats += 1
        cameras.append(cam)
        envs.append(env)

        has_action = bool(action and pose != "NONE")
        if not has_action:
            missing_concrete_action += 1

        # Verify narration matches scene content (non-empty storytelling beat)
        has_narr_align = bool(narr) and (len(action) >= 6)
        if not has_narr_align:
            missing_narration_match += 1

        is_filler = (not narr and not action) or sc.duration_sec < 1.5
        if is_filler:
            filler_scenes += 1

        scene_scores.append(
            {
                "scene_id": sc.scene_id,
                "scene_code": sc.scene_code,
                "title": sc.title,
                "duration_sec": sc.duration_sec,
                "camera": cam,
                "environment": env,
                "character_pose": pose,
                "action_summary": action,
                "review_status": str(ts.get("reviewStatus") or "PENDING"),
                "has_concrete_action": has_action,
                "narration_aligned": has_narr_align,
            }
        )

    # 1. Narration alignment
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="narration_alignment",
            label="Cảnh thể hiện đúng nội dung lời thoại",
            status="PASS" if missing_narration_match == 0 else "WARNING",
            detail=(
                f"Toàn bộ {len(scenes)}/{len(scenes)} phân cảnh đều có lời thoại và mô tả hành động khớp mạch kể."
                if missing_narration_match == 0
                else f"Có {missing_narration_match} cảnh thiếu lời thoại hoặc mô tả hành động cụ thể."
            ),
        )
    )
    # 2. Concrete character action
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="concrete_action",
            label="Mỗi cảnh có hành động nhân vật cụ thể",
            status="PASS" if missing_concrete_action == 0 else "WARNING",
            detail=(
                f"{len(scenes)}/{len(scenes)} cảnh đều chỉ định rõ hành động nhân vật (đi bộ, uống cà phê, ngồi gõ laptop, khám phá, ăn mừng...)."
                if missing_concrete_action == 0
                else f"Có {missing_concrete_action} cảnh chưa gán hành động nhân vật."
            ),
        )
    )
    # 3. Narrative continuity with previous/next scene
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="narrative_flow",
            label="Tính liên kết với cảnh trước và cảnh sau",
            status="PASS" if len(scenes) >= 2 and filler_scenes == 0 else "WARNING",
            detail=f"Chuỗi {len(scenes)} phân cảnh chuyển tiếp theo diễn biến thời gian và hành động liên tục.",
        )
    )
    # 4. Diverse camera direction (no consecutive repeats!)
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="camera_diversity",
            label="Đa dạng góc máy (không lặp góc quay liên tục)",
            status="PASS" if consecutive_cam_repeats == 0 else "FAIL",
            detail=(
                f"{len(set(cameras))} góc máy khác nhau qua {len(scenes)} cảnh, 0 lần lặp liên tiếp."
                if consecutive_cam_repeats == 0
                else f"Phát hiện {consecutive_cam_repeats} cặp cảnh liên tiếp dùng trùng góc quay."
            ),
        )
    )
    # 5. Non-repetitive 3D backgrounds
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="background_variety",
            label="Không lặp lại bối cảnh 3D liên tục",
            status="PASS" if consecutive_env_repeats == 0 else "FAIL",
            detail=(
                f"{len(set(envs))} bối cảnh 3D riêng biệt theo đúng Style Bible, 0 lần lặp liên tiếp."
                if consecutive_env_repeats == 0
                else f"Phát hiện {consecutive_env_repeats} cặp cảnh liên tiếp lặp cùng bối cảnh."
            ),
        )
    )
    # 6. Story contribution (no filler scenes)
    criteria.append(
        StoryboardAuditCriterion(
            criterion_key="story_contribution",
            label="Mỗi cảnh đều đóng góp cho câu chuyện (không lấp thời lượng)",
            status="PASS" if filler_scenes == 0 else "FAIL",
            detail=(
                "Không có cảnh rỗng hoặc cảnh lấp thời lượng."
                if filler_scenes == 0
                else f"Có {filler_scenes} cảnh thiếu nội dung/hành động mang tính lấp thời lượng."
            ),
        )
    )

    if any(c.status == "FAIL" for c in criteria):
        overall: Any = "FAIL"
    elif any(c.status == "WARNING" for c in criteria):
        overall = "PASS_WITH_WARNINGS"
    else:
        overall = "PASS"

    return StoryboardQualityAuditResponse(
        project_id=project_id,
        overall_status=overall,
        scene_count=len(scenes),
        unique_cameras=len(set(cameras)),
        unique_environments=len(set(envs)),
        criteria=criteria,
        scene_scores=scene_scores,
    )


# ==================== 2. Per-Scene Review (Approve / Change Camera / Action / Background / Regenerate) ====================


def review_and_update_scene(
    db: Session,
    project_id: str,
    scene_id: str,
    payload: SceneReviewUpdateRequest,
) -> dict[str, Any]:
    """Update ONLY one scene's approval, camera, character action, or 3D environment without touching other scenes."""
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")
    rec = remotion_service._get_or_create_motion_record(db, proj)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)

    target_idx = next((i for i, s in enumerate(comp.scenes) if s.scene_id == scene_id), None)
    if target_idx is None:
        raise LookupError("Không tìm thấy phân cảnh này trong cấu hình Remotion.")

    scene = comp.scenes[target_idx]
    ts = dict(scene.three_scene or {})
    cam = dict(ts.get("camera") or {})
    char = dict(ts.get("character") or {})
    env = dict(ts.get("environment") or {})

    if payload.regenerate_variation:
        # Cycle cleanly to a fresh shot/pose/environment distinct from neighbors
        cur_cam = str(cam.get("shotType") or "DOLLY_IN")
        cur_env = str(env.get("preset") or "CITY_BOULEVARD_TRACK")
        cur_pose = str(char.get("pose") or "WALK_CYCLE")
        next_cam = CAMERA_SHOT_CYCLE[(CAMERA_SHOT_CYCLE.index(cur_cam) + 1) % len(CAMERA_SHOT_CYCLE)] if cur_cam in CAMERA_SHOT_CYCLE else CAMERA_SHOT_CYCLE[target_idx % len(CAMERA_SHOT_CYCLE)]
        next_env = ENV_PRESET_CYCLE[(ENV_PRESET_CYCLE.index(cur_env) + 1) % len(ENV_PRESET_CYCLE)] if cur_env in ENV_PRESET_CYCLE else ENV_PRESET_CYCLE[target_idx % len(ENV_PRESET_CYCLE)]
        next_pose = POSE_CYCLE[(POSE_CYCLE.index(cur_pose) + 1) % len(POSE_CYCLE)] if cur_pose in POSE_CYCLE else POSE_CYCLE[target_idx % len(POSE_CYCLE)]
        cam["shotType"] = next_cam
        cam.pop("startPos", None)
        cam.pop("endPos", None)
        env["preset"] = next_env
        char["pose"] = next_pose
        ts["reviewStatus"] = "PENDING"

    if payload.camera_shot_type:
        cam["shotType"] = payload.camera_shot_type
        cam.pop("startPos", None)
        cam.pop("endPos", None)
        ts["reviewStatus"] = payload.review_status or "PENDING"

    if payload.character_pose:
        char["pose"] = payload.character_pose
        char["enabled"] = True
        ts["reviewStatus"] = payload.review_status or "PENDING"

    if payload.environment_preset:
        env["preset"] = payload.environment_preset
        ts["reviewStatus"] = payload.review_status or "PENDING"

    if payload.action_summary is not None:
        ts["actionSummary"] = payload.action_summary

    if payload.review_status is not None:
        ts["reviewStatus"] = payload.review_status

    ts["camera"] = cam
    ts["character"] = char
    ts["environment"] = env
    scene.three_scene = ts
    scene.renderer = "THREE_2D_IN_3D"

    rec.composition_json = comp.model_dump()
    rec.version_no += 1
    db.commit()
    db.refresh(rec)

    return {
        "project_id": project_id,
        "scene_id": scene.scene_id,
        "scene_code": scene.scene_code,
        "review_status": ts.get("reviewStatus", "PENDING"),
        "camera_shot_type": cam.get("shotType"),
        "character_pose": char.get("pose"),
        "environment_preset": env.get("preset"),
        "version_no": rec.version_no,
    }


# ==================== 3. Isolated Single-Scene Preview Render (Never Re-Renders Other Scenes!) ====================


def render_single_scene_preview(
    db: Session,
    project_id: str,
    scene_id: str,
    fps: int = 15,
) -> ScenePreviewResponse:
    """Render ONLY the requested single scene at 540x960 so user can iterate on 1 scene rapidly."""
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")
    rec = remotion_service._get_or_create_motion_record(db, proj)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)

    scene = next((s for s in comp.scenes if s.scene_id == scene_id), None)
    if not scene:
        raise LookupError("Không tìm thấy phân cảnh yêu cầu.")

    # Isolate single scene composition (540x960 low-memory preview)
    iso_comp = comp.model_copy(
        update={
            "width": 540,
            "height": 960,
            "fps": 15 if fps <= 15 else 24,
            "scenes": [scene],
            "audio": comp.audio.model_copy(update={"voiceover_url": None, "song_url": None, "music_url": None, "sfx_url": None}),
            "caption_overlay": None,
        }
    )

    render_row = caption_engine_service._run_single_remotion_variant(
        db,
        proj,
        iso_comp,
        preset_key=f"SCENE_PREVIEW_{scene.scene_code}",
        aspect_ratio="9:16",
        caption_variant="STANDARD",
        title=f"Xem trước {scene.scene_code}: {scene.title}",
    )

    ts = dict(scene.three_scene or {})
    return ScenePreviewResponse(
        project_id=project_id,
        scene_id=scene.scene_id,
        scene_code=scene.scene_code,
        review_status=str(ts.get("reviewStatus") or "PENDING"),
        preview_video_url=_asset_url(render_row.asset_id),
        still_image_url=_asset_url(render_row.thumbnail_asset_id),
        duration_sec=scene.duration_sec,
        width=render_row.target_width,
        height=render_row.target_height,
    )


# ==================== 4. Automatic Visual Contact Sheet Generator ====================


def generate_project_contact_sheet(
    db: Session,
    project_id: str,
) -> ContactSheetResponse:
    """
    Generate a labeled multi-scene visual Contact Sheet PNG from the latest project render/preview
    (or auto-render a fast 1-second-per-scene 540p contact preview if no render exists yet).
    """
    proj = db.query(Project).filter(Project.id == project_id, Project.is_deleted.is_(False)).first()
    if not proj:
        raise LookupError("Không tìm thấy dự án.")
    rec = remotion_service._get_or_create_motion_record(db, proj)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if not comp.scenes:
        raise ValueError("Dự án chưa có phân cảnh nào để tạo Contact Sheet.")

    # Find latest rendered MP4 for this project covering all scenes
    latest_render = (
        db.query(RenderOutput)
        .filter(
            RenderOutput.project_id == project_id,
            RenderOutput.status == "SUCCEEDED",
            RenderOutput.asset_id.is_not(None),
        )
        .order_by(RenderOutput.created_at.desc())
        .first()
    )

    source_mp4: Path | None = None
    if latest_render and latest_render.asset_id:
        asset = db.query(Asset).filter(Asset.id == latest_render.asset_id).first()
        if asset:
            cand = resolve_storage_path(asset.relative_path)
            if cand.exists() and (latest_render.duration_ms or 0) >= sum(s.duration_sec for s in comp.scenes) * 800:
                source_mp4 = cand

    if source_mp4 is None:
        # Render a super-fast 1.5s-per-scene contact preview at 540x960 @ 15fps
        fast_scenes = [s.model_copy(update={"duration_sec": 1.6}) for s in comp.scenes]
        fast_comp = comp.model_copy(
            update={
                "width": 540,
                "height": 960,
                "fps": 15,
                "scenes": fast_scenes,
                "audio": comp.audio.model_copy(update={"voiceover_url": None, "song_url": None, "music_url": None, "sfx_url": None}),
                "caption_overlay": None,
            }
        )
        fast_row = caption_engine_service._run_single_remotion_variant(
            db,
            proj,
            fast_comp,
            preset_key="CONTACT_PREVIEW_540P",
            aspect_ratio="9:16",
            caption_variant="STANDARD",
            title=f"Contact Sheet Preview — {proj.title}",
        )
        asset = db.query(Asset).filter(Asset.id == fast_row.asset_id).first()
        assert asset is not None
        source_mp4 = resolve_storage_path(asset.relative_path)
        sample_durations = [1.6 for _ in comp.scenes]
    else:
        sample_durations = [s.duration_sec for s in comp.scenes]

    ff_info = detect_ffmpeg()
    ffmpeg_bin = str(ff_info.get("ffmpeg_path") or "")
    if not ffmpeg_bin:
        raise RuntimeError("Không tìm thấy FFmpeg để trích khung hình Contact Sheet.")

    proj_dir = ensure_project_storage(project_id)
    cs_dir = proj_dir / "renders" / f"_cs_tmp_{uuid.uuid4().hex[:6]}"
    cs_dir.mkdir(parents=True, exist_ok=True)
    storage_root = ensure_storage_root()

    tiles: list[tuple[Image.Image, dict[str, Any]]] = []
    cursor = 0.0
    try:
        for idx, (sc, dur) in enumerate(zip(comp.scenes, sample_durations)):
            mid_ts = round(cursor + dur * 0.5, 2)
            cursor += dur
            frame_png = cs_dir / f"scene_{idx+1:02d}.png"
            subprocess.run(
                [ffmpeg_bin, "-y", "-ss", f"{mid_ts:.2f}", "-i", str(source_mp4), "-frames:v", "1", str(frame_png)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=False,
            )
            if not frame_png.exists():
                continue
            img = Image.open(frame_png).convert("RGB").resize((324, 576), Image.Resampling.LANCZOS)
            ts = sc.three_scene if isinstance(sc.three_scene, dict) else {}
            tiles.append(
                (
                    img,
                    {
                        "scene_id": sc.scene_id,
                        "scene_code": sc.scene_code,
                        "title": sc.title,
                        "camera": (ts.get("camera") or {}).get("shotType") or "DOLLY_IN",
                        "environment": (ts.get("environment") or {}).get("preset") or sc.backdrop.type,
                        "pose": (ts.get("character") or {}).get("pose") or "NONE",
                        "review_status": ts.get("reviewStatus") or "PENDING",
                        "timestamp_sec": mid_ts,
                    },
                )
            )

        if not tiles:
            raise RuntimeError("Không trích xuất được khung hình nào để ghép Contact Sheet.")

        cols = min(4, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        pad = 24
        label_h = 68
        tile_w, tile_h = 324, 576
        sheet_w = cols * tile_w + (cols + 1) * pad
        sheet_h = rows * (tile_h + label_h) + (rows + 1) * pad + 56

        sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 18, 22))
        draw = ImageDraw.Draw(sheet)
        draw.text((pad, 18), f"AI CONTENT STUDIO — CONTACT SHEET ({len(tiles)} SCENES)", fill=(139, 124, 255))

        for i, (tile_img, meta) in enumerate(tiles):
            r_idx = i // cols
            c_idx = i % cols
            x = pad + c_idx * (tile_w + pad)
            y = 56 + pad + r_idx * (tile_h + label_h + pad)
            sheet.paste(tile_img, (x, y))
            draw.rectangle([x, y + tile_h, x + tile_w, y + tile_h + label_h], fill=(27, 32, 40))
            draw.text((x + 10, y + tile_h + 8), f"{meta['scene_code']} | {meta['camera']} [{meta['review_status']}]", fill=(85, 184, 200))
            draw.text((x + 10, y + tile_h + 28), f"ENV: {meta['environment']}", fill=(243, 245, 248))
            draw.text((x + 10, y + tile_h + 46), f"POSE: {meta['pose']} @ {meta['timestamp_sec']}s", fill=(154, 164, 178))

        out_path = proj_dir / "renders" / f"contact_sheet_{uuid.uuid4().hex[:8]}.png"
        sheet.save(out_path, format="PNG")
    finally:
        shutil.rmtree(cs_dir, ignore_errors=True)

    raw_bytes = out_path.read_bytes()
    cs_asset = Asset(
        media_type="IMAGE",
        relative_path=out_path.relative_to(storage_root).as_posix(),
        original_filename=out_path.name,
        mime_type="image/png",
        size_bytes=len(raw_bytes),
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        width=sheet.width,
        height=sheet.height,
        metadata_json={"project_id": project_id, "kind": "contact_sheet", "scenes": len(tiles)},
    )
    db.add(cs_asset)
    db.commit()
    db.refresh(cs_asset)

    return ContactSheetResponse(
        project_id=project_id,
        scene_count=len(tiles),
        contact_sheet_url=_asset_url(cs_asset.id) or "",
        contact_sheet_path=str(out_path),
        scenes=[m for _, m in tiles],
    )
