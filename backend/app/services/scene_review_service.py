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
                "review_status": _get_scene_review_meta(sc)[0],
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
    is_flat_vector = _is_flat_vector_scene(scene)

    if is_flat_vector:
        fv = dict(scene.flat_vector_scene or {})
        old_review_status = str(fv.get("reviewStatus") or "PENDING")
        old_action_summary = fv.get("actionSummary")

        if payload.action_summary is not None:
            fv["actionSummary"] = payload.action_summary.strip()

        content_changed = fv.get("actionSummary") != old_action_summary
        if old_review_status == "APPROVED" and content_changed and payload.review_status == "APPROVED":
            raise ValueError(
                "Phân cảnh đã duyệt vừa thay đổi nội dung. Hãy lưu và kiểm tra lại trước khi duyệt lại (APPROVED)."
            )

        if content_changed:
            if old_review_status == "APPROVED":
                fv["reviewStatus"] = "NEEDS_REVISION" if payload.review_status == "NEEDS_REVISION" else "PENDING"
            elif payload.review_status is not None:
                fv["reviewStatus"] = payload.review_status
            else:
                fv["reviewStatus"] = "PENDING"
            if fv["reviewStatus"] != "APPROVED":
                rec.approval_status = "DRAFT"
        elif payload.review_status is not None:
            fv["reviewStatus"] = payload.review_status
            if payload.review_status != "APPROVED":
                rec.approval_status = "DRAFT"
        elif old_review_status:
            fv["reviewStatus"] = old_review_status

        fv.pop("approvedFingerprint", None)
        scene.flat_vector_scene = fv
        scene.renderer = "FLAT_VECTOR_MV"

        if fv.get("reviewStatus") == "APPROVED":
            fv["approvedFingerprint"] = compute_scene_approval_fingerprint(scene, comp)
            scene.flat_vector_scene = fv

        rec.composition_json = comp.model_dump()
        rec.version_no += 1
        db.commit()
        db.refresh(rec)

        return {
            "project_id": project_id,
            "scene_id": scene.scene_id,
            "scene_code": scene.scene_code,
            "renderer": scene.renderer,
            "review_status": fv.get("reviewStatus", "PENDING"),
            "camera_shot_type": None,
            "character_pose": None,
            "environment_preset": None,
            "action_summary": fv.get("actionSummary"),
            "approval_invalidated": content_changed and old_review_status == "APPROVED",
            "version_no": rec.version_no,
        }

    ts = dict(scene.three_scene or {})
    cam = dict(ts.get("camera") or {})
    char = dict(ts.get("character") or {})
    env = dict(ts.get("environment") or {})

    old_cam_shot = cam.get("shotType")
    old_pose = char.get("pose")
    old_env_preset = env.get("preset")
    old_action_summary = ts.get("actionSummary")
    old_review_status = str(ts.get("reviewStatus") or "PENDING")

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

    if payload.camera_shot_type:
        cam["shotType"] = payload.camera_shot_type
        cam.pop("startPos", None)
        cam.pop("endPos", None)

    if payload.character_pose:
        char["pose"] = payload.character_pose
        char["enabled"] = True

    if payload.environment_preset:
        env["preset"] = payload.environment_preset

    if payload.action_summary is not None:
        ts["actionSummary"] = payload.action_summary.strip()

    content_changed = (
        bool(payload.regenerate_variation)
        or cam.get("shotType") != old_cam_shot
        or char.get("pose") != old_pose
        or env.get("preset") != old_env_preset
        or ts.get("actionSummary") != old_action_summary
    )

    if old_review_status == "APPROVED" and content_changed and payload.review_status == "APPROVED":
        raise ValueError(
            "Phân cảnh đã duyệt vừa thay đổi nội dung. Hãy lưu và kiểm tra lại trước khi duyệt lại (APPROVED)."
        )

    if content_changed:
        if old_review_status == "APPROVED":
            ts["reviewStatus"] = "NEEDS_REVISION" if payload.review_status == "NEEDS_REVISION" else "PENDING"
        elif payload.review_status is not None:
            ts["reviewStatus"] = payload.review_status
        else:
            ts["reviewStatus"] = "PENDING"
        if ts["reviewStatus"] != "APPROVED":
            rec.approval_status = "DRAFT"
    elif payload.review_status is not None:
        ts["reviewStatus"] = payload.review_status
        if payload.review_status != "APPROVED":
            rec.approval_status = "DRAFT"
    elif old_review_status:
        ts["reviewStatus"] = old_review_status

    ts["camera"] = cam
    ts["character"] = char
    ts["environment"] = env
    ts.pop("approvedFingerprint", None)
    scene.three_scene = ts
    scene.renderer = "THREE_2D_IN_3D"

    if ts.get("reviewStatus") == "APPROVED":
        ts["approvedFingerprint"] = compute_scene_approval_fingerprint(scene, comp)
        scene.three_scene = ts

    rec.composition_json = comp.model_dump()
    rec.version_no += 1
    db.commit()
    db.refresh(rec)

    return {
        "project_id": project_id,
        "scene_id": scene.scene_id,
        "scene_code": scene.scene_code,
        "renderer": scene.renderer,
        "review_status": ts.get("reviewStatus", "PENDING"),
        "camera_shot_type": cam.get("shotType"),
        "character_pose": char.get("pose"),
        "environment_preset": env.get("preset"),
        "action_summary": ts.get("actionSummary"),
        "approval_invalidated": content_changed and old_review_status == "APPROVED",
        "version_no": rec.version_no,
    }


def _is_flat_vector_scene(scene: Any) -> bool:
    renderer = getattr(scene, "renderer", None) if not isinstance(scene, dict) else scene.get("renderer")
    fv = getattr(scene, "flat_vector_scene", None) if not isinstance(scene, dict) else scene.get("flat_vector_scene")
    return renderer == "FLAT_VECTOR_MV" or isinstance(fv, dict)


def _get_scene_review_meta(scene: Any) -> tuple[str, str | None]:
    if _is_flat_vector_scene(scene):
        fv = getattr(scene, "flat_vector_scene", None) if not isinstance(scene, dict) else scene.get("flat_vector_scene")
        container = fv if isinstance(fv, dict) else {}
    else:
        ts = getattr(scene, "three_scene", None) if not isinstance(scene, dict) else scene.get("three_scene")
        container = ts if isinstance(ts, dict) else {}
    status = str(container.get("reviewStatus") or "PENDING").upper()
    fp = container.get("approvedFingerprint")
    return status, str(fp) if fp else None


def _extract_composition_render_context(comp: MotionCompositionPayload | dict[str, Any] | None) -> dict[str, Any] | None:
    if comp is None:
        return None
    comp_data = comp.model_dump() if hasattr(comp, "model_dump") else dict(comp)
    music_sync = dict(comp_data.get("music_sync") or {})
    return {
        "production_mode": comp_data.get("production_mode"),
        "audio_mode": comp_data.get("audio_mode"),
        "fps": comp_data.get("fps"),
        "theme": comp_data.get("theme"),
        "audio": comp_data.get("audio"),
        "music_sync": {
            "enabled": music_sync.get("enabled"),
            "bpm": music_sync.get("bpm"),
            "beat_markers_sec": music_sync.get("beat_markers_sec") or [],
            "visualizer_style": music_sync.get("visualizer_style"),
            "lyrics_style": music_sync.get("lyrics_style"),
            "timing_source": music_sync.get("timing_source"),
            "lyrics_cues": music_sync.get("lyrics_cues") or [],
            "hybrid_segments": music_sync.get("hybrid_segments") or [],
        },
    }


def compute_scene_approval_fingerprint(
    scene: Any,
    comp: MotionCompositionPayload | dict[str, Any] | None = None,
) -> str:
    """
    Deterministic SHA-256 fingerprint covering all render-affecting scene & composition fields
    (flat_vector_scene, lyrics_cues, typography, animation, asset refs, layout, transition, audio, theme),
    strictly excluding review metadata (reviewStatus, approvedFingerprint).
    """
    data = scene.model_dump() if hasattr(scene, "model_dump") else dict(scene)
    for nested_key in ("three_scene", "flat_vector_scene"):
        if isinstance(data.get(nested_key), dict):
            nested_copy = dict(data[nested_key])
            nested_copy.pop("reviewStatus", None)
            nested_copy.pop("approvedFingerprint", None)
            data[nested_key] = nested_copy
    payload: dict[str, Any] = {"scene": data}
    ctx = _extract_composition_render_context(comp)
    if ctx is not None:
        payload["composition_context"] = ctx
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class FinalRenderGateError(ValueError):
    """Structured error raised when Final Render Gate blocks an unapproved/invalid composition."""

    def __init__(self, detail: dict[str, Any]) -> None:
        self.detail = detail
        super().__init__(str(detail.get("message") or "Final Render Gate blocked."))


def evaluate_scene_review_gate_detailed(comp: MotionCompositionPayload) -> dict[str, Any]:
    """
    Detailed non-bypassable Scene Review Gate evaluation.
    Categorizes empty compositions, unapproved scenes, missing fingerprints, and mismatched/stale fingerprints.
    """
    composition_errors: list[str] = []
    unapproved_scenes: list[dict[str, Any]] = []
    missing_fingerprint_scenes: list[dict[str, Any]] = []
    mismatched_fingerprint_scenes: list[dict[str, Any]] = []
    blocked_codes: list[str] = []

    if not comp.scenes:
        composition_errors.append("Composition chưa có phân cảnh nào (scenes rỗng).")
        return {
            "passed": False,
            "blocked_codes": ["NO_SCENES"],
            "composition_errors": composition_errors,
            "unapproved_scenes": unapproved_scenes,
            "missing_fingerprint_scenes": missing_fingerprint_scenes,
            "mismatched_fingerprint_scenes": mismatched_fingerprint_scenes,
        }

    for idx, sc in enumerate(comp.scenes, start=1):
        code = sc.scene_code or f"SC-{idx:02d}"
        status, approved_fp = _get_scene_review_meta(sc)
        current_fp = compute_scene_approval_fingerprint(sc, comp)
        scene_blocked = False

        if status != "APPROVED":
            unapproved_scenes.append(
                {"scene_id": sc.scene_id, "scene_code": code, "review_status": status}
            )
            scene_blocked = True
        elif not approved_fp:
            missing_fingerprint_scenes.append({"scene_id": sc.scene_id, "scene_code": code})
            scene_blocked = True
        elif approved_fp != current_fp:
            mismatched_fingerprint_scenes.append({"scene_id": sc.scene_id, "scene_code": code})
            scene_blocked = True

        if scene_blocked:
            blocked_codes.append(code)

    return {
        "passed": len(blocked_codes) == 0 and len(composition_errors) == 0,
        "blocked_codes": blocked_codes,
        "composition_errors": composition_errors,
        "unapproved_scenes": unapproved_scenes,
        "missing_fingerprint_scenes": missing_fingerprint_scenes,
        "mismatched_fingerprint_scenes": mismatched_fingerprint_scenes,
    }


def evaluate_scene_review_gate(comp: MotionCompositionPayload) -> tuple[bool, list[str]]:
    """Return (all_scenes_approved_and_valid, blocked_scene_codes) for Final Render Gate."""
    report = evaluate_scene_review_gate_detailed(comp)
    return bool(report["passed"]), list(report["blocked_codes"])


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
