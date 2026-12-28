from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from PIL import Image
from sqlalchemy.orm import Session, selectinload

from app.core.config import REPO_ROOT
from app.core.storage import (
    detect_ffmpeg,
    ensure_project_storage,
    ensure_storage_root,
    resolve_storage_path,
)
from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    Asset,
    AudioTrack,
    CaptionTrack,
    GenerationJob,
    JobEvent,
    JobStatus,
    MotionComposition,
    Project,
    ProjectStatus,
    ProviderCapability,
    RenderOutput,
    Scene,
    Storyboard,
    SubtitleTrack,
    UsageLedger,
    VideoTake,
)
from app.providers.base import ProviderError, TextGenerationProvider
from app.schemas.production import RenderOutputResponse
from app.schemas.remotion import (
    MotionAudioSpec,
    MotionBackdropSpec,
    MotionCompositionPayload,
    MotionHudSpec,
    MotionMediaLayerSpec,
    MotionSceneSpec,
    MotionSubtitleSpec,
    MotionThemeSpec,
    MotionTypographySpec,
    ProductionModeLiteral,
    RemotionApproveRequest,
    RemotionCompositionRecordResponse,
    RemotionGenerateConfigRequest,
    RemotionRenderRequest,
    RemotionRuntimeStatus,
    RemotionUpdateRequest,
    RemotionWorkspaceResponse,
    StructuredAIMotionPlan,
    SubtitleCueSpec,
)
from app.services import media_service
from app.services.render_service import _serialize_render

REMOTION_DIR = REPO_ROOT / "remotion"
REMOTION_RENDER_SCRIPT = REMOTION_DIR / "scripts" / "render-video.mjs"
ASSET_URL_RE = re.compile(r"/api/v1/assets/([0-9a-fA-F\-]{36})")
ALLOWED_FOOTAGE_VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
ALLOWED_FOOTAGE_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


def _scene_code(order: int) -> str:
    return f"SC-{order:02d}"


def _dimensions_for_aspect(aspect_ratio: str, *, preview_mode: bool = False) -> tuple[int, int]:
    if aspect_ratio == "16:9":
        return (960, 540) if preview_mode else (1920, 1080)
    return (540, 960) if preview_mode else (1080, 1920)


def _detect_node_executable() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    win_default = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs" / "node.exe"
    if win_default.exists():
        return str(win_default)
    pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs" / "node.exe"
    if pf.exists():
        return str(pf)
    return None


def _detect_browser_executable() -> str | None:
    candidates = [
        os.environ.get("REMOTION_BROWSER_EXECUTABLE"),
        str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe"),
        str(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
        str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def get_remotion_runtime_status() -> RemotionRuntimeStatus:
    node_bin = _detect_node_executable()
    node_version: str | None = None
    if node_bin:
        try:
            proc = subprocess.run(
                [node_bin, "-v"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                node_version = proc.stdout.strip()
        except Exception:
            node_version = None

    pkg_json = REMOTION_DIR / "package.json"
    remotion_pkg = REMOTION_DIR / "node_modules" / "remotion" / "package.json"
    remotion_installed = pkg_json.exists() and remotion_pkg.exists() and REMOTION_RENDER_SCRIPT.exists()
    remotion_version: str | None = None
    if remotion_pkg.exists():
        try:
            remotion_version = json.loads(remotion_pkg.read_text(encoding="utf-8")).get("version")
        except Exception:
            remotion_version = None

    browser_exec = _detect_browser_executable()
    ff = detect_ffmpeg()
    ffmpeg_available = bool(ff.get("available"))

    return RemotionRuntimeStatus(
        node_available=bool(node_bin and node_version),
        node_version=node_version,
        remotion_installed=remotion_installed,
        remotion_version=remotion_version,
        browser_executable=browser_exec,
        ffmpeg_available=ffmpeg_available,
        license_note=(
            "Remotion License: Miễn phí cho cá nhân, dự án cá nhân và tổ chức ≤3 người; "
            "cần giấy phép thương mại nếu sử dụng cho doanh nghiệp lớn hơn."
        ),
        ready_to_render=bool(node_bin and remotion_installed and ffmpeg_available),
    )


def _require_project(db: Session, project_id: str) -> Project:
    proj = (
        db.query(Project)
        .options(selectinload(Project.brief))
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


def _parse_srt_to_cues(srt_text: str) -> list[SubtitleCueSpec]:
    if not srt_text or not srt_text.strip():
        return []
    cues: list[SubtitleCueSpec] = []
    time_re = re.compile(
        r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
    )
    blocks = re.split(r"\r?\n\r?\n+", srt_text.strip())
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        match = None
        text_start = 0
        for idx, ln in enumerate(lines):
            m = time_re.search(ln)
            if m:
                match = m
                text_start = idx + 1
                break
        if not match or text_start >= len(lines):
            continue
        h1, m1, s1, ms1, h2, m2, s2, ms2 = [int(x) for x in match.groups()]
        start_sec = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
        end_sec = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
        body = " ".join(lines[text_start:]).strip()
        if body and end_sec > start_sec:
            cues.append(SubtitleCueSpec(start_sec=round(start_sec, 2), end_sec=round(end_sec, 2), text=body))
    return cues


def _build_cues_from_scenes(scenes: list[MotionSceneSpec]) -> list[SubtitleCueSpec]:
    cues: list[SubtitleCueSpec] = []
    cursor = 0.0
    for sc in scenes:
        text = (sc.narration_text or sc.typography.headline or "").strip()
        dur = max(1.5, float(sc.duration_sec))
        if text:
            # Split long narration into crisp 2-part subtitle cues for readable Vietnamese timing
            words = text.split()
            if len(words) > 14 and dur >= 4.0:
                mid = len(words) // 2
                p1 = " ".join(words[:mid])
                p2 = " ".join(words[mid:])
                half = dur / 2.0
                cues.append(SubtitleCueSpec(start_sec=round(cursor + 0.1, 2), end_sec=round(cursor + half - 0.05, 2), text=p1))
                cues.append(SubtitleCueSpec(start_sec=round(cursor + half + 0.05, 2), end_sec=round(cursor + dur - 0.1, 2), text=p2))
            else:
                cues.append(SubtitleCueSpec(start_sec=round(cursor + 0.1, 2), end_sec=round(cursor + dur - 0.1, 2), text=text))
        cursor += dur
    return cues


def _infer_scene_visuals(
    sc: Scene,
    idx: int,
    total: int,
    production_mode: ProductionModeLiteral,
    selected_take: VideoTake | None,
) -> tuple[MotionBackdropSpec, MotionMediaLayerSpec, list[dict[str, Any]], MotionTypographySpec, MotionHudSpec]:
    combined = f"{sc.title} {sc.narration_text} {sc.visual_description} {sc.video_prompt}".lower()

    # Smart heuristic backdrop & actors from scene content (zero hardcoded story text)
    time_progression = ["DAWN", "DAY", "DAY", "SUNSET", "NEON_NIGHT", "NIGHT"]
    time_of_day = time_progression[min(idx, len(time_progression) - 1)]
    if any(k in combined for k in ("sáng", "bình minh", "dawn", "morning", "thức giấc", "7h", "7 giờ")):
        time_of_day = "DAWN"
    elif any(k in combined for k in ("hoàng hôn", "chiều", "sunset", "tan làm", "18h", "17h")):
        time_of_day = "SUNSET"
    elif any(k in combined for k in ("đêm", "khuya", "tối", "night", "22h", "23h", "0h")):
        time_of_day = "NEON_NIGHT"

    backdrop_type: Any = "TECH_CITY"
    actors: list[dict[str, Any]] = []
    if any(k in combined for k in ("tàu", "metro", "train", "di chuyển", "commute", "đến công ty", "ga")):
        backdrop_type = "TECH_CITY" if idx == 0 else "SUBWAY_TRAIN"
        actors.append({"kind": "MOVING_TRAIN", "direction": "LTR", "speed": 1.15, "track_y_pct": 66, "style": "METRO_CYBER"})
        actors.append({"kind": "DEVELOPER_CHARACTER", "pose": "COMMUTE", "position": "BOTTOM_CENTER", "scale": 1.0, "mood": "FOCUSED"})
        actors.append({"kind": "FLOATING_ICONS", "icons": ["CLOCK", "COFFEE", "CODE"]})
    elif any(k in combined for k in ("bug", "lỗi", "debug", "sửa lỗi", "fix", "error")):
        backdrop_type = "DEV_WORKSPACE"
        actors.append({"kind": "CODE_TERMINAL_CARD", "accent_label": "DEBUGGER · TRACE", "position": "TOP", "lines": ["$ pytest -v", "ERR: NullPointer in syncWorker()", "> patching edge case...", "✓ 29/29 tests passed!"]})
        actors.append({"kind": "DEVELOPER_CHARACTER", "pose": "DEBUGGING", "position": "BOTTOM_CENTER", "scale": 0.96, "mood": "FOCUSED"})
        actors.append({"kind": "FLOATING_ICONS", "icons": ["BUG", "TERMINAL", "CHECK"]})
    elif any(k in combined for k in ("deploy", "ra mắt", "thành công", "hoàn thành", "ship", "release", "kết")):
        backdrop_type = "TECH_CITY"
        actors.append({"kind": "MOVING_TRAIN", "direction": "RTL", "speed": 1.0, "track_y_pct": 66, "style": "SHINKANSEN"})
        actors.append({"kind": "DEVELOPER_CHARACTER", "pose": "DEPLOY_CELEBRATE", "position": "BOTTOM_CENTER", "scale": 1.04, "mood": "EXCITED"})
        actors.append({"kind": "FLOATING_ICONS", "icons": ["ROCKET", "CHECK", "GIT"]})
    elif any(k in combined for k in ("cà phê", "coffee", "nghỉ", "trưa", "break")):
        backdrop_type = "DEV_WORKSPACE"
        actors.append({"kind": "DEVELOPER_CHARACTER", "pose": "COFFEE_BREAK", "position": "BOTTOM_CENTER", "scale": 1.02, "mood": "HAPPY"})
        actors.append({"kind": "FLOATING_ICONS", "icons": ["COFFEE", "CLOCK", "CODE"]})
    elif any(k in combined for k in ("code", "lập trình", "bàn làm việc", "màn hình", "terminal", "dự án", "văn phòng")):
        backdrop_type = "DEV_WORKSPACE"
        actors.append({"kind": "CODE_TERMINAL_CARD", "accent_label": "STUDIO · MAIN", "position": "TOP", "lines": ["$ git checkout -b feature/ai", "$ npm run build", "✓ Compiled in 1.4s", "> Ready for review"]})
        actors.append({"kind": "DEVELOPER_CHARACTER", "pose": "CODING", "position": "BOTTOM_CENTER", "scale": 0.96, "mood": "FOCUSED"})
        actors.append({"kind": "FLOATING_ICONS", "icons": ["CODE", "GIT", "CPU"]})
    elif any(k in combined for k in ("vũ trụ", "sao", "thiên hà", "space", "cosmos")):
        backdrop_type = "COSMOS_GRADIENT"
        actors.append({"kind": "FLOATING_ICONS", "icons": ["CPU", "ROCKET"]})
    else:
        backdrop_type = "TECH_CITY" if idx % 2 == 0 else "DATA_GRID"
        if production_mode == "MOTION_GRAPHICS":
            actors.append({"kind": "FLOATING_ICONS", "icons": ["CODE", "TERMINAL", "ROCKET"]})

    media_layer = MotionMediaLayerSpec(media_type="NONE")
    if production_mode in ("CINEMATIC_AI", "REAL_FOOTAGE"):
        if selected_take and selected_take.asset_id:
            media_layer = MotionMediaLayerSpec(
                asset_url=_asset_url(selected_take.asset_id),
                media_type="VIDEO",
                fit="COVER",
                ken_burns="NONE",
                opacity=1.0,
                overlay_dim=0.32,
            )
            backdrop_type = "FOOTAGE_ONLY"
            actors = []
        elif sc.selected_image_asset_id:
            media_layer = MotionMediaLayerSpec(
                asset_url=_asset_url(sc.selected_image_asset_id),
                media_type="IMAGE",
                fit="COVER",
                ken_burns="ZOOM_IN" if idx % 2 == 0 else "PAN_RIGHT",
                opacity=1.0,
                overlay_dim=0.35,
            )
            backdrop_type = "FOOTAGE_ONLY"
            actors = []

    transitions = ["FADE", "SLIDE_LEFT", "SLIDE_UP", "ZOOM_IN", "WIPE"]
    animations = ["WORD_POP", "SPRING_UP", "SLIDE_SPLIT", "WORD_POP"]
    headline = (sc.title or f"Cảnh {idx + 1}").strip()
    subheadline = ""
    if sc.narration_text:
        words = sc.narration_text.strip().split()
        subheadline = " ".join(words[:10]) + ("..." if len(words) > 10 else "")

    typography = MotionTypographySpec(
        kicker=f"{_scene_code(sc.scene_order)} · PHÂN CẢNH {idx + 1}/{max(1, total)}",
        headline=headline,
        subheadline=subheadline if production_mode == "MOTION_GRAPHICS" else None,
        animation=animations[idx % len(animations)],
        position="LOWER_THIRD" if media_layer.media_type != "NONE" else "TOP",
        highlight_words=[w for w in headline.split() if len(w) >= 4][:2],
    )
    backdrop = MotionBackdropSpec(
        type=backdrop_type,
        time_of_day=time_of_day,
        parallax_speed=1.0,
        particles="CODE_RAIN" if backdrop_type == "DATA_GRID" else "BOKEH",
    )
    hud = MotionHudSpec(
        time_badge=f"CẢNH {idx + 1}/{max(1, total)}",
        show_scene_code=True,
        show_progress_bar=True,
    )
    return backdrop, media_layer, actors, typography, hud


def _build_default_composition_from_project(
    db: Session,
    project: Project,
    production_mode: ProductionModeLiteral = "MOTION_GRAPHICS",
    aspect_ratio: str | None = None,
    fps: int = 30,
) -> MotionCompositionPayload:
    resolved_aspect = aspect_ratio or (project.aspect_ratio if project.aspect_ratio in ("9:16", "16:9") else "9:16")
    width, height = _dimensions_for_aspect(resolved_aspect)
    safe_fps: Any = 60 if fps == 60 else 30

    scenes = _get_project_scenes(db, project.id)
    takes = (
        db.query(VideoTake)
        .filter(VideoTake.project_id == project.id, VideoTake.status.in_(["SELECTED", "READY"]))
        .order_by(VideoTake.created_at.desc())
        .all()
    )
    selected_take_by_scene: dict[str, VideoTake] = {}
    for tk in takes:
        if tk.status == "SELECTED" and tk.scene_id not in selected_take_by_scene:
            selected_take_by_scene[tk.scene_id] = tk
    for tk in takes:
        if tk.scene_id not in selected_take_by_scene:
            selected_take_by_scene[tk.scene_id] = tk

    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    voice_track = next((t for t in tracks if t.track_type == "VOICEOVER" and t.asset_id), None)
    music_track = next((t for t in tracks if t.track_type in ("MUSIC", "AMBIENCE") and t.asset_id), None)

    subtitle_row = (
        db.query(SubtitleTrack)
        .filter(SubtitleTrack.project_id == project.id)
        .order_by(SubtitleTrack.updated_at.desc())
        .first()
    )

    motion_scenes: list[MotionSceneSpec] = []
    if scenes:
        for idx, sc in enumerate(scenes):
            backdrop, media_layer, actors, typography, hud = _infer_scene_visuals(
                sc, idx, len(scenes), production_mode, selected_take_by_scene.get(sc.id)
            )
            motion_scenes.append(
                MotionSceneSpec(
                    scene_id=sc.id,
                    scene_code=_scene_code(sc.scene_order),
                    title=sc.title,
                    duration_sec=max(2.0, float(sc.duration_sec or 5)),
                    narration_text=sc.narration_text or "",
                    transition_in="FADE" if idx == 0 else (["SLIDE_LEFT", "SLIDE_UP", "ZOOM_IN", "FADE"][idx % 4]),
                    backdrop=backdrop,
                    media_layer=media_layer,
                    actors=actors,
                    typography=typography,
                    hud=hud,
                )
            )
    else:
        # Honest fallback when project has no scenes yet
        motion_scenes.append(
            MotionSceneSpec(
                scene_id=f"intro-{project.id[:8]}",
                scene_code="SC-01",
                title=project.title,
                duration_sec=6.0,
                narration_text=project.description or project.title,
                transition_in="FADE",
                backdrop=MotionBackdropSpec(type="TECH_CITY", time_of_day="NEON_NIGHT", parallax_speed=1.0, particles="BOKEH"),
                media_layer=MotionMediaLayerSpec(media_type="NONE"),
                actors=[
                    {"kind": "FLOATING_ICONS", "icons": ["CODE", "TERMINAL", "ROCKET"]},
                ],
                typography=MotionTypographySpec(
                    kicker="AI CONTENT STUDIO · REMOTION",
                    headline=project.title,
                    subheadline="Tạo Storyboard hoặc thêm phân cảnh để dựng hoàn chỉnh",
                    animation="WORD_POP",
                    position="CENTER",
                ),
                hud=MotionHudSpec(time_badge="00:00", show_scene_code=True, show_progress_bar=True),
            )
        )

    # Smart voiceover sync: ensure total duration covers the full Vietnamese voiceover!
    if voice_track and voice_track.duration_ms and voice_track.duration_ms > 0 and motion_scenes:
        voice_sec = voice_track.duration_ms / 1000.0 + 0.8
        current_total = sum(s.duration_sec for s in motion_scenes)
        if abs(voice_sec - current_total) > 0.8 and current_total > 0:
            scale = voice_sec / current_total
            for s in motion_scenes:
                s.duration_sec = round(max(2.0, min(25.0, s.duration_sec * scale)), 2)

    cues = _parse_srt_to_cues(subtitle_row.content_text) if subtitle_row else []
    if not cues:
        cues = _build_cues_from_scenes(motion_scenes)

    return MotionCompositionPayload(
        title=project.title,
        production_mode=production_mode,
        width=width,
        height=height,
        fps=safe_fps,
        theme=MotionThemeSpec(),
        audio=MotionAudioSpec(
            voiceover_url=_asset_url(voice_track.asset_id) if voice_track else None,
            voiceover_volume=1.0,
            music_url=_asset_url(music_track.asset_id) if music_track else None,
            music_volume=0.26,
            duck_music_during_voice=True,
            fade_out_sec=1.5,
        ),
        subtitles=MotionSubtitleSpec(
            enabled=True,
            style="KARAOKE_PILL",
            cues=cues,
        ),
        scenes=motion_scenes,
    )


def _compute_total_sec_and_frames(comp: MotionCompositionPayload) -> tuple[float, int]:
    fps = comp.fps or 30
    total_frames = sum(max(fps, round(max(1.5, s.duration_sec) * fps)) for s in comp.scenes)
    total_frames = max(fps * 2, total_frames)
    return round(total_frames / fps, 2), total_frames


def _serialize_record(
    rec: MotionComposition,
    caption_overlay: dict[str, Any] | None = None,
) -> RemotionCompositionRecordResponse:
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if caption_overlay is not None and comp.caption_overlay is None:
        comp = comp.model_copy(update={"caption_overlay": caption_overlay})
    total_sec, total_frames = _compute_total_sec_and_frames(comp)
    return RemotionCompositionRecordResponse(
        id=rec.id,
        project_id=rec.project_id,
        production_mode=rec.production_mode,  # type: ignore[arg-type]
        aspect_ratio=rec.aspect_ratio,
        width=rec.width,
        height=rec.height,
        fps=rec.fps,
        approval_status=rec.approval_status,
        version_no=rec.version_no,
        total_duration_sec=total_sec,
        total_frames=total_frames,
        composition=comp,
        updated_at=rec.updated_at,
    )


def _get_or_create_motion_record(db: Session, project: Project) -> MotionComposition:
    rec = (
        db.query(MotionComposition)
        .filter(MotionComposition.project_id == project.id)
        .first()
    )
    if rec:
        return rec
    default_mode: ProductionModeLiteral = "MOTION_GRAPHICS"
    selected_take_exists = (
        db.query(VideoTake)
        .filter(VideoTake.project_id == project.id, VideoTake.status == "SELECTED")
        .first()
        is not None
    )
    if selected_take_exists:
        default_mode = "CINEMATIC_AI"

    aspect = project.aspect_ratio if project.aspect_ratio in ("9:16", "16:9") else "9:16"
    comp = _build_default_composition_from_project(db, project, default_mode, aspect, 30)
    rec = MotionComposition(
        project_id=project.id,
        production_mode=default_mode,
        aspect_ratio=aspect,
        width=comp.width,
        height=comp.height,
        fps=comp.fps,
        composition_json=comp.model_dump(),
        approval_status="DRAFT",
        version_no=1,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_remotion_workspace(db: Session, project_id: str) -> RemotionWorkspaceResponse:
    project = _require_project(db, project_id)
    rec = _get_or_create_motion_record(db, project)
    scenes = _get_project_scenes(db, project.id)
    selected_takes_count = (
        db.query(VideoTake)
        .filter(VideoTake.project_id == project.id, VideoTake.status == "SELECTED")
        .count()
    )
    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    voiceovers = [
        {
            "id": t.id,
            "title": t.title,
            "url": _asset_url(t.asset_id),
            "duration_ms": t.duration_ms,
            "voice_id": t.voice_id,
        }
        for t in tracks
        if t.track_type == "VOICEOVER" and t.asset_id
    ]
    musics = [
        {
            "id": t.id,
            "title": t.title,
            "url": _asset_url(t.asset_id),
            "duration_ms": t.duration_ms,
            "rights_note": t.rights_note,
        }
        for t in tracks
        if t.track_type in ("MUSIC", "AMBIENCE") and t.asset_id
    ]
    recent_renders = (
        db.query(RenderOutput)
        .filter(RenderOutput.project_id == project.id, RenderOutput.render_engine == "REMOTION")
        .order_by(RenderOutput.created_at.desc())
        .limit(8)
        .all()
    )
    caption_track = (
        db.query(CaptionTrack)
        .filter(CaptionTrack.project_id == project.id)
        .order_by(CaptionTrack.updated_at.desc())
        .first()
    )
    preview_caption_overlay: dict[str, Any] | None = None
    if caption_track is not None:
        from app.services import caption_engine_service

        preview_caption_overlay = caption_engine_service.build_caption_overlay_payload(caption_track)

    return RemotionWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_aspect_ratio=project.aspect_ratio,
        runtime=get_remotion_runtime_status(),
        composition_record=_serialize_record(rec, caption_overlay=preview_caption_overlay),
        available_voiceovers=voiceovers,
        available_music=musics,
        selected_takes_count=selected_takes_count,
        scenes_count=len(scenes),
        recent_remotion_renders=[_serialize_render(r, project).model_dump(mode="json") for r in recent_renders],
    )


def generate_motion_config(
    db: Session,
    project_id: str,
    payload: RemotionGenerateConfigRequest,
    text_provider: TextGenerationProvider,
) -> RemotionCompositionRecordResponse:
    project = _require_project(db, project_id)
    base_comp = _build_default_composition_from_project(
        db,
        project,
        production_mode=payload.production_mode,
        aspect_ratio=payload.aspect_ratio,
        fps=payload.fps,
    )

    if payload.use_ai and base_comp.scenes:
        scene_summaries = "\n".join(
            f"- {s.scene_code} ({s.duration_sec}s): Tiêu đề='{s.title}' | Lời thoại='{s.narration_text}'"
            for s in base_comp.scenes
        )
        prompt = (
            f"Thiết kế cấu hình Motion Graphics Remotion bằng tiếng Việt có dấu chuẩn cho dự án:\n"
            f"Tiêu đề: {project.title}\n"
            f"Chế độ sản xuất: {payload.production_mode}\n"
            f"Định dạng: {payload.aspect_ratio} ({base_comp.width}x{base_comp.height} @ {payload.fps}fps)\n"
            f"Định hướng phong cách: {payload.style_direction or 'Điện ảnh, hiện đại, typography tiếng Việt sắc nét'}\n\n"
            f"Danh sách phân cảnh:\n{scene_summaries}\n\n"
            "Với MỖI scene_code ở trên, hãy đề xuất:\n"
            "- headline (ngắn gọn 3-7 từ tiếng Việt có dấu, cực ấn tượng cho kinetic typography)\n"
            "- subheadline (1 câu ngắn bổ trợ <=10 từ)\n"
            "- kicker (nhãn giờ hoặc chương ngắn gọn, VD: '07:00 · KHỞI ĐẦU')\n"
            "- highlight_words (1-2 từ khóa tiếng Việt cần tô sáng)\n"
            "- typography_animation ('WORD_POP'|'SPRING_UP'|'TYPEWRITER'|'SLIDE_SPLIT')\n"
            "- transition_in ('FADE'|'SLIDE_LEFT'|'SLIDE_UP'|'ZOOM_IN'|'WIPE')\n"
            "- backdrop_type ('TECH_CITY'|'SUBWAY_TRAIN'|'DEV_WORKSPACE'|'DATA_GRID'|'COSMOS_GRADIENT')\n"
            "- time_of_day ('DAWN'|'DAY'|'SUNSET'|'NIGHT'|'NEON_NIGHT')\n"
            "- particles ('BOKEH'|'CODE_RAIN'|'STARS'|'RAIN_STREAKS'|'NONE')\n"
            "- developer_pose ('NONE'|'COMMUTE'|'CODING'|'COFFEE_BREAK'|'DEBUGGING'|'DEPLOY_CELEBRATE'|'WALKING')\n"
            "- developer_mood ('FOCUSED'|'TIRED'|'HAPPY'|'EXCITED')\n"
            "- include_moving_train (true nếu cảnh có tàu/thành phố chuyển động)\n"
            "- floating_icons (tối đa 3 icon phù hợp)\n"
            "- terminal_lines (2-4 dòng code/command ngắn nếu cảnh lập trình/debug, để rỗng nếu không cần)\n"
            "- time_badge (VD: '07:15 AM', '14:30 PM', '21:45 PM')\n"
        )
        system_instruction = (
            "Bạn là Senior Motion Designer chuyên Remotion và Kinetic Typography tiếng Việt. "
            "Luôn trả về đúng schema JSON, tiếng Việt đúng chính tả và đầy đủ dấu."
        )
        job = GenerationJob(
            project_id=project.id,
            job_type="REMOTION_MOTION_PLAN",
            provider=text_provider.capabilities.provider_key,
            model="auto",
            status=JobStatus.RUNNING.value,
            input_json={"production_mode": payload.production_mode, "aspect_ratio": payload.aspect_ratio},
        )
        db.add(job)
        db.commit()

        try:
            ai_result = text_provider.generate_structured(
                system_instruction=system_instruction,
                prompt=prompt,
                response_schema=StructuredAIMotionPlan,
                temperature=0.6,
            )
            plan: StructuredAIMotionPlan = ai_result.data
            job.model = ai_result.model
            plan_map = {item.scene_code.upper(): item for item in plan.scenes}

            if plan.accent_primary.startswith("#"):
                base_comp.theme.accent_primary = plan.accent_primary
            if plan.accent_secondary.startswith("#"):
                base_comp.theme.accent_secondary = plan.accent_secondary
            base_comp.theme.cinematic_grade = plan.cinematic_grade

            for idx, sc in enumerate(base_comp.scenes):
                ai_sc = plan_map.get(sc.scene_code.upper()) or (
                    plan.scenes[idx] if idx < len(plan.scenes) else None
                )
                if not ai_sc:
                    continue
                sc.transition_in = ai_sc.transition_in
                if sc.media_layer.media_type == "NONE":
                    sc.backdrop = MotionBackdropSpec(
                        type=ai_sc.backdrop_type,
                        time_of_day=ai_sc.time_of_day,
                        parallax_speed=1.0,
                        particles=ai_sc.particles,
                    )
                    new_actors: list[dict[str, Any]] = []
                    if ai_sc.include_moving_train:
                        new_actors.append(
                            {
                                "kind": "MOVING_TRAIN",
                                "direction": "LTR" if idx % 2 == 0 else "RTL",
                                "speed": 1.15,
                                "track_y_pct": 66,
                                "style": "METRO_CYBER" if idx % 2 == 0 else "SHINKANSEN",
                            }
                        )
                    if ai_sc.terminal_lines:
                        new_actors.append(
                            {
                                "kind": "CODE_TERMINAL_CARD",
                                "accent_label": ai_sc.terminal_label or "DEV TERMINAL",
                                "position": "TOP",
                                "lines": ai_sc.terminal_lines[:5],
                            }
                        )
                    if ai_sc.developer_pose != "NONE":
                        new_actors.append(
                            {
                                "kind": "DEVELOPER_CHARACTER",
                                "pose": ai_sc.developer_pose,
                                "position": "BOTTOM_CENTER",
                                "scale": 1.0,
                                "mood": ai_sc.developer_mood,
                            }
                        )
                    if ai_sc.floating_icons:
                        new_actors.append(
                            {"kind": "FLOATING_ICONS", "icons": ai_sc.floating_icons[:4]}
                        )
                    sc.actors = new_actors
                has_character = any(a.get("kind") == "DEVELOPER_CHARACTER" for a in sc.actors)
                safe_pos = (
                    "LOWER_THIRD"
                    if sc.media_layer.media_type != "NONE"
                    else ("TOP" if has_character else ai_sc.typography_position)
                )
                sc.typography = MotionTypographySpec(
                    kicker=ai_sc.kicker or sc.typography.kicker,
                    headline=ai_sc.headline or sc.typography.headline,
                    subheadline=ai_sc.subheadline or None,
                    animation=ai_sc.typography_animation,
                    position=safe_pos,
                    highlight_words=ai_sc.highlight_words[:4],
                )
                sc.hud = MotionHudSpec(
                    time_badge=ai_sc.time_badge or sc.hud.time_badge,
                    show_scene_code=True,
                    show_progress_bar=True,
                )

            job.status = JobStatus.SUCCEEDED.value
            job.progress = 100
            job.completed_at = _utcnow()
            db.add(
                UsageLedger(
                    project_id=project.id,
                    job_id=job.id,
                    provider=ai_result.provider,
                    capability=ProviderCapability.TEXT.value,
                    model=ai_result.model,
                    input_tokens=ai_result.usage.input_tokens,
                    output_tokens=ai_result.usage.output_tokens,
                    total_tokens=ai_result.usage.total_tokens,
                    billing_source="API_BILLING",
                    estimated_cost_usd=None,
                    price_source="UNCONFIGURED",
                )
            )
            db.commit()
        except ProviderError as exc:
            job.status = JobStatus.FAILED.value
            job.error_code = exc.code
            job.error_message = exc.message
            job.completed_at = _utcnow()
            db.commit()
            raise

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project.id).first()
    if rec is None:
        rec = MotionComposition(
            project_id=project.id,
            production_mode=payload.production_mode,
            aspect_ratio=payload.aspect_ratio,
            width=base_comp.width,
            height=base_comp.height,
            fps=base_comp.fps,
            composition_json=base_comp.model_dump(),
            approval_status="DRAFT",
            version_no=1,
        )
        db.add(rec)
    else:
        rec.production_mode = payload.production_mode
        rec.aspect_ratio = payload.aspect_ratio
        rec.width = base_comp.width
        rec.height = base_comp.height
        rec.fps = base_comp.fps
        rec.composition_json = base_comp.model_dump()
        rec.approval_status = "DRAFT"
        rec.version_no += 1

    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def _scene_content_signature(
    scene: MotionSceneSpec,
    comp: MotionCompositionPayload | None = None,
) -> str:
    from app.services import scene_review_service

    return scene_review_service.compute_scene_approval_fingerprint(scene, comp)


def save_motion_composition(
    db: Session,
    project_id: str,
    payload: RemotionUpdateRequest,
) -> RemotionCompositionRecordResponse:
    project = _require_project(db, project_id)
    width, height = _dimensions_for_aspect(payload.aspect_ratio)
    comp = payload.composition.model_copy(
        update={
            "production_mode": payload.production_mode,
            "width": width,
            "height": height,
            "fps": payload.fps,
        }
    )

    rec = db.query(MotionComposition).filter(MotionComposition.project_id == project.id).first()
    if rec is None:
        rec = MotionComposition(
            project_id=project.id,
            production_mode=payload.production_mode,
            aspect_ratio=payload.aspect_ratio,
            width=width,
            height=height,
            fps=payload.fps,
            composition_json=comp.model_dump(),
            approval_status="DRAFT",
            version_no=1,
        )
        db.add(rec)
    else:
        old_comp = MotionCompositionPayload.model_validate(rec.composition_json)
        old_by_id = {sc.scene_id: sc for sc in old_comp.scenes}
        for sc in comp.scenes:
            old_sc = old_by_id.get(sc.scene_id)
            is_fv = sc.renderer == "FLAT_VECTOR_MV" or isinstance(sc.flat_vector_scene, dict)
            field_name = "flat_vector_scene" if is_fv else "three_scene"
            old_container = (
                getattr(old_sc, field_name, None)
                if (old_sc is not None and isinstance(getattr(old_sc, field_name, None), dict))
                else {}
            )
            cur_container = getattr(sc, field_name, None)
            if old_sc is not None and _scene_content_signature(sc, comp) == _scene_content_signature(old_sc, old_comp):
                if isinstance(cur_container, dict) or old_container.get("reviewStatus") or old_container.get("approvedFingerprint"):
                    preserved = dict(cur_container or {})
                    if "reviewStatus" in old_container:
                        preserved["reviewStatus"] = old_container["reviewStatus"]
                    else:
                        preserved.pop("reviewStatus", None)
                    if "approvedFingerprint" in old_container:
                        preserved["approvedFingerprint"] = old_container["approvedFingerprint"]
                    else:
                        preserved.pop("approvedFingerprint", None)
                    setattr(sc, field_name, preserved)
            elif isinstance(cur_container, dict):
                updated = dict(cur_container)
                updated["reviewStatus"] = "PENDING"
                updated.pop("approvedFingerprint", None)
                setattr(sc, field_name, updated)
        rec.production_mode = payload.production_mode
        rec.aspect_ratio = payload.aspect_ratio
        rec.width = width
        rec.height = height
        rec.fps = payload.fps
        rec.composition_json = comp.model_dump()
        rec.approval_status = "DRAFT"
        rec.version_no += 1

    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def approve_motion_composition(
    db: Session,
    project_id: str,
    payload: RemotionApproveRequest,
) -> RemotionCompositionRecordResponse:
    project = _require_project(db, project_id)
    rec = _get_or_create_motion_record(db, project)
    rec.approval_status = "APPROVED"
    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.FINAL.value,
            target_id=rec.id,
            state=ApprovalState.APPROVED.value,
            user_note=payload.user_note or "Phê duyệt cấu hình Motion Graphics Remotion",
        )
    )
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def upload_real_footage_for_scene(
    db: Session,
    project_id: str,
    scene_id: str,
    file: UploadFile,
) -> RemotionCompositionRecordResponse:
    project = _require_project(db, project_id)
    rec = _get_or_create_motion_record(db, project)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)

    target_scene = next((s for s in comp.scenes if s.scene_id == scene_id), None)
    if not target_scene:
        raise LookupError("Không tìm thấy phân cảnh trong cấu hình Remotion.")

    orig_name = file.filename or "footage.mp4"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_FOOTAGE_VIDEO_EXTS and ext not in ALLOWED_FOOTAGE_IMAGE_EXTS:
        raise ValueError("Chỉ hỗ trợ tệp video (.mp4/.mov/.webm/.mkv) hoặc ảnh (.png/.jpg/.jpeg/.webp).")

    project_dir = ensure_project_storage(project.id)
    target_dir = project_dir / "source" / "real_footage"
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"footage_{uuid.uuid4().hex[:10]}{ext}"
    out_path = target_dir / stored_name

    hasher = hashlib.sha256()
    size_bytes = 0
    with out_path.open("wb") as fh:
        while chunk := file.file.read(1024 * 1024):
            fh.write(chunk)
            hasher.update(chunk)
            size_bytes += len(chunk)
    if size_bytes == 0:
        out_path.unlink(missing_ok=True)
        raise ValueError("Tệp tải lên rỗng.")

    width = None
    height = None
    duration_ms = None
    is_video = ext in ALLOWED_FOOTAGE_VIDEO_EXTS
    mime_type = "video/mp4" if is_video else "image/png"

    if is_video:
        probe = media_service.probe_video(out_path)
        width = probe.width
        height = probe.height
        duration_ms = probe.duration_ms
    else:
        with Image.open(out_path) as im:
            width, height = im.size
        mime_type = f"image/{'jpeg' if ext in ('.jpg', '.jpeg') else ext.lstrip('.')}"

    storage_root = ensure_storage_root()
    rel_path = out_path.relative_to(storage_root).as_posix()
    asset = Asset(
        media_type="VIDEO" if is_video else "IMAGE",
        relative_path=rel_path,
        original_filename=orig_name,
        mime_type=mime_type,
        size_bytes=size_bytes,
        sha256=hasher.hexdigest(),
        width=width,
        height=height,
        duration_ms=duration_ms,
        metadata_json={"project_id": project.id, "scene_id": scene_id, "source": "user_real_footage"},
    )
    db.add(asset)
    db.flush()

    target_scene.media_layer = MotionMediaLayerSpec(
        asset_url=_asset_url(asset.id),
        media_type="VIDEO" if is_video else "IMAGE",
        fit="COVER",
        ken_burns="NONE" if is_video else "ZOOM_IN",
        opacity=1.0,
        overlay_dim=0.30,
    )
    target_scene.backdrop.type = "FOOTAGE_ONLY"
    comp.production_mode = "REAL_FOOTAGE"
    rec.production_mode = "REAL_FOOTAGE"
    rec.composition_json = comp.model_dump()
    rec.approval_status = "DRAFT"
    rec.version_no += 1
    db.commit()
    db.refresh(rec)
    return _serialize_record(rec)


def _build_local_media_map(db: Session, comp: MotionCompositionPayload) -> dict[str, str]:
    urls: set[str] = set()
    if comp.audio.voiceover_url:
        urls.add(comp.audio.voiceover_url)
    if comp.audio.song_url:
        urls.add(comp.audio.song_url)
    if comp.audio.music_url:
        urls.add(comp.audio.music_url)
    if comp.audio.sfx_url:
        urls.add(comp.audio.sfx_url)
    for sc in comp.scenes:
        if sc.media_layer.asset_url:
            urls.add(sc.media_layer.asset_url)
        if isinstance(sc.layered_25d_scene, dict) and sc.layered_25d_scene.get("approvedKeyframeUrl"):
            urls.add(str(sc.layered_25d_scene["approvedKeyframeUrl"]))
        if isinstance(sc.cartoon_3d_scene, dict) and sc.cartoon_3d_scene.get("approvedKeyframeUrl"):
            urls.add(str(sc.cartoon_3d_scene["approvedKeyframeUrl"]))

    media_map: dict[str, str] = {}
    for u in urls:
        match = ASSET_URL_RE.search(u)
        if not match:
            continue
        asset_id = match.group(1)
        asset = db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            continue
        local_path = resolve_storage_path(asset.relative_path)
        if local_path.exists():
            media_map[u] = str(local_path.resolve())
    return media_map


def execute_remotion_render(
    db: Session,
    project_id: str,
    payload: RemotionRenderRequest,
) -> RenderOutputResponse:
    project = _require_project(db, project_id)
    runtime = get_remotion_runtime_status()
    if not runtime.ready_to_render:
        raise RuntimeError(
            "Môi trường Remotion chưa sẵn sàng trên máy (cần Node.js, thư viện remotion/node_modules và FFmpeg)."
        )

    rec = _get_or_create_motion_record(db, project)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)
    if not comp.scenes:
        raise ValueError("Cấu hình Remotion chưa có phân cảnh nào để render.")

    aspect_ratio = payload.aspect_ratio or rec.aspect_ratio
    preview_mode = bool(getattr(payload, "preview_mode", False))
    width, height = _dimensions_for_aspect(aspect_ratio, preview_mode=preview_mode)
    fps: Any = payload.fps or comp.fps or 30
    prod_mode: ProductionModeLiteral = payload.production_mode or comp.production_mode

    if prod_mode == "FLAT_VECTOR_MUSIC_VIDEO" and not preview_mode:
        from app.services import flat_vector_mv_service

        flat_vector_mv_service.validate_flat_vector_final_render_gate(
            db,
            project.id,
            rec,
            requested_outputs=[aspect_ratio],
            fps=int(fps),
        )

    comp = comp.model_copy(
        update={
            "width": width,
            "height": height,
            "fps": fps,
            "production_mode": prod_mode,
        }
    )

    project_dir = ensure_project_storage(project.id)
    render_dir = project_dir / "renders"
    tmp_dir = render_dir / f"_remotion_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    preset_key = f"{aspect_ratio}_{'1080P' if min(width, height) >= 1080 else '720P'}_{fps}FPS"
    safe_preset = preset_key.lower().replace(":", "x")
    out_filename = f"remotion_{safe_preset}_{uuid.uuid4().hex[:8]}.mp4"
    out_path = render_dir / out_filename

    props_path = tmp_dir / "props.json"
    media_map_path = tmp_dir / "media_map.json"
    media_map = _build_local_media_map(db, comp)
    props_path.write_text(json.dumps(comp.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    media_map_path.write_text(json.dumps(media_map, ensure_ascii=False, indent=2), encoding="utf-8")

    job = GenerationJob(
        project_id=project.id,
        job_type="REMOTION_RENDER",
        provider="remotion_local",
        model=f"remotion-{runtime.remotion_version or '4.x'}",
        status=JobStatus.RUNNING.value,
        input_json={
            "preset": preset_key,
            "production_mode": prod_mode,
            "width": width,
            "height": height,
            "fps": fps,
            "scenes_count": len(comp.scenes),
        },
    )
    db.add(job)
    db.flush()
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="INFO",
            message=f"Bắt đầu render Remotion {width}×{height} @ {fps}fps ({prod_mode})...",
        )
    )
    db.commit()

    node_bin = _detect_node_executable() or "node"
    env = os.environ.copy()
    ff_info = detect_ffmpeg()
    extra_paths = [
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin"),
    ]
    if ff_info.get("ffmpeg_path"):
        extra_paths.insert(0, str(Path(str(ff_info["ffmpeg_path"])).parent))
    env["PATH"] = os.pathsep.join(extra_paths + [env.get("PATH", "")])
    # Respect laptop 16GB RAM / 4GB VRAM constraint (concurrency 1-2)
    env.setdefault("REMOTION_CONCURRENCY", "2")

    try:
        proc = subprocess.run(
            [
                node_bin,
                str(REMOTION_RENDER_SCRIPT),
                "--props",
                str(props_path),
                "--output",
                str(out_path),
                "--media-map",
                str(media_map_path),
            ],
            cwd=str(REMOTION_DIR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
        )
        combined_log = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        if proc.returncode != 0 or not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError(f"Remotion render thất bại (exit {proc.returncode}): {combined_log[-1400:]}")

        probe = media_service.probe_video(out_path)
        sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
        size_bytes = out_path.stat().st_size
        storage_root = ensure_storage_root()
        rel_path = out_path.relative_to(storage_root).as_posix()

        # Extract a clean thumbnail frame via FFmpeg
        thumb_asset_id: str | None = None
        try:
            thumb_path = render_dir / f"thumb_{out_filename}.jpg"
            media_service.generate_thumbnail(out_path, thumb_path, probe.duration_ms)
            if thumb_path.exists() and thumb_path.stat().st_size > 0:
                t_asset = Asset(
                    media_type="IMAGE",
                    relative_path=thumb_path.relative_to(storage_root).as_posix(),
                    original_filename=thumb_path.name,
                    mime_type="image/jpeg",
                    size_bytes=thumb_path.stat().st_size,
                    sha256=hashlib.sha256(thumb_path.read_bytes()).hexdigest(),
                    width=probe.width,
                    height=probe.height,
                    metadata_json={"project_id": project.id, "kind": "remotion_thumbnail"},
                )
                db.add(t_asset)
                db.flush()
                thumb_asset_id = t_asset.id
        except Exception:
            thumb_asset_id = None

        asset = Asset(
            media_type="VIDEO",
            relative_path=rel_path,
            original_filename=out_filename,
            mime_type="video/mp4",
            size_bytes=size_bytes,
            sha256=sha,
            width=probe.width or width,
            height=probe.height or height,
            duration_ms=probe.duration_ms,
            metadata_json={"project_id": project.id, "render_engine": "REMOTION", "production_mode": prod_mode, "fps": fps},
        )
        db.add(asset)
        db.flush()

        render_row = RenderOutput(
            project_id=project.id,
            job_id=job.id,
            title=payload.title or f"{project.title} (Remotion {aspect_ratio} · {fps}fps)",
            preset=preset_key,
            aspect_ratio=aspect_ratio,
            target_width=probe.width or width,
            target_height=probe.height or height,
            fps=float(probe.fps or fps),
            source_max_resolution=f"{width}×{height} (Vector/Remotion)",
            upscaled=False,
            burn_subtitles=bool(comp.subtitles.enabled),
            audio_ducking=bool(comp.audio.duck_music_during_voice),
            transition_type=comp.scenes[0].transition_in if comp.scenes else "FADE",
            asset_id=asset.id,
            thumbnail_asset_id=thumb_asset_id,
            duration_ms=probe.duration_ms,
            size_bytes=size_bytes,
            video_codec=probe.video_codec or "h264",
            audio_codec=probe.audio_codec,
            has_audio=probe.has_audio,
            render_engine="REMOTION",
            production_mode=prod_mode,
            ffmpeg_log=combined_log[-8000:],
            status="SUCCEEDED",
            timeline_snapshot_json={
                "render_engine": "REMOTION",
                "production_mode": prod_mode,
                "scenes_count": len(comp.scenes),
                "has_voiceover": bool(comp.audio.voiceover_url),
                "has_music": bool(comp.audio.music_url),
                "has_subtitles": bool(comp.subtitles.enabled),
            },
        )
        db.add(render_row)

        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"render_id": render_row.id, "asset_id": asset.id, "size_bytes": size_bytes}
        project.status = ProjectStatus.COMPLETED.value
        db.commit()
        db.refresh(render_row)
        return _serialize_render(render_row, project)
    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_message = str(exc)[:1000]
        job.completed_at = _utcnow()
        db.commit()
        raise
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
