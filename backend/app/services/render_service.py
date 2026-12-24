from __future__ import annotations

import hashlib
import shutil
import subprocess
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy.orm import Session, selectinload

from app.core.storage import (
    detect_ffmpeg,
    ensure_project_storage,
    ensure_storage_root,
    resolve_storage_path,
)
from app.models import (
    Asset,
    AudioTrack,
    GenerationJob,
    JobEvent,
    JobStatus,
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
from app.providers.base import AudioGenerationProvider, ProviderError
from app.providers.registry import ensure_default_providers, resolve_provider_credential_status
from app.schemas.production import (
    AudioRenderWorkspaceResponse,
    AudioTrackResponse,
    AudioTrackUpdateRequest,
    RenderEstimateResponse,
    RenderExecuteRequest,
    RenderOutputResponse,
    RenderPresetSpec,
    SubtitleTrackResponse,
    SubtitleUpsertRequest,
    TTSGenerateRequest,
    TTSVoiceResponse,
)
from app.services import media_service

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"}

RENDER_PRESETS: dict[str, RenderPresetSpec] = {
    "16:9_1080P": RenderPresetSpec(
        preset_key="16:9_1080P",
        label="YouTube 16:9 · Full HD 1080p (30fps)",
        aspect_ratio="16:9",
        width=1920,
        height=1080,
        fps=30.0,
        note="Chuẩn xuất phổ biến cho YouTube & video kiến thức ngang.",
    ),
    "16:9_720P": RenderPresetSpec(
        preset_key="16:9_720P",
        label="Ngang 16:9 · HD 720p (30fps · Nhanh)",
        aspect_ratio="16:9",
        width=1280,
        height=720,
        fps=30.0,
        note="Xuất nhanh, dung lượng gọn, phù hợp kiểm tra bản dựng nháp.",
    ),
    "9:16_1080P": RenderPresetSpec(
        preset_key="9:16_1080P",
        label="TikTok / Shorts 9:16 · Full HD 1080×1920 (30fps)",
        aspect_ratio="9:16",
        width=1080,
        height=1920,
        fps=30.0,
        note="Chuẩn video dọc cho TikTok, YouTube Shorts và Reels.",
    ),
    "9:16_720P": RenderPresetSpec(
        preset_key="9:16_720P",
        label="Dọc 9:16 · HD 720×1280 (30fps · Nhanh)",
        aspect_ratio="9:16",
        width=720,
        height=1280,
        fps=30.0,
        note="Bản dựng dọc tốc độ cao để kiểm tra nhịp dựng.",
    ),
    "16:9_4K_UPSCALE": RenderPresetSpec(
        preset_key="16:9_4K_UPSCALE",
        label="YouTube 16:9 · 4K 3840×2160 (Có ghi rõ upscale nếu nguồn thấp hơn)",
        aspect_ratio="16:9",
        width=3840,
        height=2160,
        fps=30.0,
        note="Chỉ khuyến nghị khi nguồn video/ảnh đạt độ phân giải cao; hệ thống sẽ gắn nhãn Upscale nếu nguồn thấp hơn 4K.",
    ),
}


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


def _probe_audio_duration_ms(file_path: Path) -> int | None:
    if file_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(file_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return int((frames / rate) * 1000)
        except Exception:
            pass
    ff = detect_ffmpeg()
    ffprobe = ff.get("ffprobe_path")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    str(ffprobe),
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(file_path),
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return int(float(proc.stdout.strip()) * 1000)
        except Exception:
            pass
    return None


def _format_srt_time(ms: int) -> str:
    safe = max(0, int(ms))
    hours = safe // 3_600_000
    rem = safe % 3_600_000
    mins = rem // 60_000
    rem %= 60_000
    secs = rem // 1000
    millis = rem % 1000
    return f"{hours:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def _build_srt_from_scenes(scenes: list[Scene]) -> str:
    blocks: list[str] = []
    cursor_ms = 0
    idx = 1
    for sc in scenes:
        dur_ms = max(1000, sc.duration_sec * 1000)
        text = sc.narration_text.strip() or sc.title.strip()
        if text:
            blocks.append(
                f"{idx}\n{_format_srt_time(cursor_ms)} --> {_format_srt_time(cursor_ms + dur_ms)}\n{text}"
            )
            idx += 1
        cursor_ms += dur_ms
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def _serialize_track(track: AudioTrack, scene_map: dict[str, Scene]) -> AudioTrackResponse:
    sc = scene_map.get(track.scene_id) if track.scene_id else None
    return AudioTrackResponse(
        id=track.id,
        project_id=track.project_id,
        scene_id=track.scene_id,
        scene_code=_scene_code(sc.scene_order) if sc else None,
        track_type=track.track_type,
        title=track.title,
        speaker_name=track.speaker_name,
        voice_id=track.voice_id,
        provider=track.provider,
        model=track.model,
        transcript_text=track.transcript_text,
        asset_id=track.asset_id,
        audio_url=_asset_url(track.asset_id),
        duration_ms=track.duration_ms,
        volume_db=track.volume_db,
        start_offset_ms=track.start_offset_ms,
        ducking_enabled=track.ducking_enabled,
        rights_note=track.rights_note,
        status=track.status,
        created_at=track.created_at,
    )


def _serialize_render(r: RenderOutput, project: Project | None = None) -> RenderOutputResponse:
    return RenderOutputResponse(
        id=r.id,
        project_id=r.project_id,
        project_title=project.title if project else None,
        project_type=project.project_type if project else None,
        job_id=r.job_id,
        title=r.title,
        preset=r.preset,
        aspect_ratio=r.aspect_ratio,
        target_width=r.target_width,
        target_height=r.target_height,
        fps=r.fps,
        source_max_resolution=r.source_max_resolution,
        upscaled=r.upscaled,
        burn_subtitles=r.burn_subtitles,
        audio_ducking=r.audio_ducking,
        transition_type=r.transition_type,
        asset_id=r.asset_id,
        video_url=_asset_url(r.asset_id),
        thumbnail_url=_asset_url(r.thumbnail_asset_id),
        duration_ms=r.duration_ms,
        size_bytes=r.size_bytes,
        video_codec=r.video_codec,
        audio_codec=r.audio_codec,
        has_audio=r.has_audio,
        render_engine=getattr(r, "render_engine", "FFMPEG") or "FFMPEG",
        production_mode=getattr(r, "production_mode", "CINEMATIC_AI") or "CINEMATIC_AI",
        ffmpeg_log=r.ffmpeg_log,
        status=r.status,
        created_at=r.created_at,
    )


def get_audio_render_workspace(
    db: Session,
    project_id: str,
    audio_provider: AudioGenerationProvider,
) -> AudioRenderWorkspaceResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}

    providers = ensure_default_providers(db)
    tts_cfg = next((p for p in providers if p.provider_key == "vietnamese_tts"), None)
    tts_configured = audio_provider.is_configured()
    tts_model = (tts_cfg.default_model if tts_cfg and tts_cfg.default_model else "gemini-2.5-flash-preview-tts")

    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    sub = (
        db.query(SubtitleTrack)
        .filter(SubtitleTrack.project_id == project.id)
        .order_by(SubtitleTrack.updated_at.desc())
        .first()
    )
    renders = (
        db.query(RenderOutput)
        .filter(RenderOutput.project_id == project.id)
        .order_by(RenderOutput.created_at.desc())
        .all()
    )

    return AudioRenderWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        project_status=project.status,
        project_aspect_ratio=project.aspect_ratio,
        tts_configured=tts_configured,
        tts_model=tts_model,
        ffmpeg_available=bool(detect_ffmpeg().get("available")),
        voices=[
            TTSVoiceResponse(
                voice_id=v.voice_id,
                label=v.label,
                style_note=v.style_note,
                language_support=v.language_support,
            )
            for v in audio_provider.list_voices()
        ],
        presets=list(RENDER_PRESETS.values()),
        tracks=[_serialize_track(t, scene_map) for t in tracks],
        subtitle=(
            SubtitleTrackResponse(
                id=sub.id,
                project_id=sub.project_id,
                language=sub.language,
                format=sub.format,
                content_text=sub.content_text,
                asset_id=sub.asset_id,
                download_url=_asset_url(sub.asset_id),
                burn_in=sub.burn_in,
                updated_at=sub.updated_at,
            )
            if sub
            else None
        ),
        renders=[_serialize_render(r, project) for r in renders],
    )


def generate_tts_track(
    db: Session,
    project_id: str,
    payload: TTSGenerateRequest,
    audio_provider: AudioGenerationProvider,
) -> AudioTrackResponse:
    project = _require_project(db, project_id)
    if not payload.confirm_cost:
        raise ValueError("Vui lòng xác nhận trước khi gửi yêu cầu tổng hợp giọng đọc AI (confirm_cost=true).")

    scenes = _get_project_scenes(db, project.id)
    scene_map = {s.id: s for s in scenes}
    if payload.scene_id and payload.scene_id not in scene_map:
        raise LookupError("Không tìm thấy phân cảnh gắn cho bản thu giọng đọc.")

    job = GenerationJob(
        project_id=project.id,
        job_type="AUDIO_TTS_GENERATION",
        provider=audio_provider.capabilities.provider_key,
        input_json={
            "scene_id": payload.scene_id,
            "voice_id": payload.voice_id,
            "language_code": payload.language_code,
            "characters": len(payload.text),
        },
        status=JobStatus.RUNNING.value,
        progress=20,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(JobEvent(job_id=job.id, event_type="STARTED", message=f"Bắt đầu tổng hợp giọng đọc ({payload.voice_id})."))
    db.commit()

    try:
        res = audio_provider.synthesize_speech(
            text=payload.text,
            voice_id=payload.voice_id,
            language_code=payload.language_code,
            style_instruction=payload.style_instruction,
            multi_speaker_voices=payload.multi_speaker_voices,
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=exc.message))
        db.commit()
        raise

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    ext = ".mp3" if "mpeg" in res.mime_type else ".wav"
    dest = (project_dir / "audio" / f"tts_{uuid.uuid4().hex[:10]}{ext}").resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(res.audio_bytes)
    dur_ms = _probe_audio_duration_ms(dest)

    asset = Asset(
        media_type="AUDIO",
        relative_path=dest.relative_to(storage_root).as_posix(),
        original_filename=dest.name,
        mime_type=res.mime_type,
        size_bytes=len(res.audio_bytes),
        sha256=hashlib.sha256(res.audio_bytes).hexdigest(),
        duration_ms=dur_ms,
        metadata_json={"project_id": project.id, "voice_id": res.voice_id, "provider": res.provider},
    )
    db.add(asset)
    db.flush()

    track = AudioTrack(
        project_id=project.id,
        scene_id=payload.scene_id,
        track_type="VOICEOVER",
        title=payload.title.strip(),
        speaker_name=(payload.speaker_name or "Người dẫn chuyện").strip(),
        voice_id=res.voice_id,
        provider=res.provider,
        model=res.model,
        transcript_text=payload.text.strip(),
        asset_id=asset.id,
        duration_ms=dur_ms,
        volume_db=payload.volume_db,
        start_offset_ms=0,
        ducking_enabled=False,
        rights_note="Tạo trực tiếp bởi Gemini TTS cho dự án cá nhân.",
        status="READY",
    )
    db.add(track)

    job.model = res.model
    job.status = JobStatus.SUCCEEDED.value
    job.progress = 100
    job.completed_at = _utcnow()
    job.actual_usage_json = res.usage.to_dict()
    job.output_json = {"audio_track_id": track.id, "duration_ms": dur_ms}
    db.add(JobEvent(job_id=job.id, event_type="SUCCEEDED", message="Hoàn tất tạo tệp giọng đọc AI."))
    db.add(
        UsageLedger(
            job_id=job.id,
            project_id=project.id,
            provider=res.provider,
            model=res.model,
            capability=ProviderCapability.AUDIO.value,
            input_tokens=res.usage.input_tokens,
            output_tokens=res.usage.output_tokens,
            total_tokens=res.usage.total_tokens,
            usage_units_json={"characters": len(payload.text), "duration_ms": dur_ms},
            price_source="UNCONFIGURED",
        )
    )
    if project.status in (ProjectStatus.TAKE_REVIEW.value, ProjectStatus.VISUAL_APPROVED.value, ProjectStatus.STORYBOARD_APPROVED.value):
        project.status = ProjectStatus.AUDIO_PRODUCTION.value
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(track)
    return _serialize_track(track, scene_map)


def upload_audio_track(
    db: Session,
    project_id: str,
    file: UploadFile,
    *,
    track_type: str = "MUSIC",
    title: str | None = None,
    scene_id: str | None = None,
    volume_db: float = -12.0,
    rights_note: str | None = None,
) -> AudioTrackResponse:
    project = _require_project(db, project_id)
    orig_name = file.filename or "audio_track.wav"
    ext = Path(orig_name).suffix.lower() or ".wav"
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError("Chỉ hỗ trợ tệp âm thanh WAV, MP3, M4A, AAC, OGG hoặc FLAC.")
    if track_type not in ("VOICEOVER", "MUSIC", "SFX", "AMBIENCE"):
        raise ValueError("Loại track âm thanh không hợp lệ (VOICEOVER, MUSIC, SFX, AMBIENCE).")

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    dest = (project_dir / "audio" / f"upload_{uuid.uuid4().hex[:10]}{ext}").resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    raw = dest.read_bytes()
    if not raw:
        dest.unlink(missing_ok=True)
        raise ValueError("Tệp âm thanh rỗng.")

    dur_ms = _probe_audio_duration_ms(dest)
    mime_map = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".flac": "audio/flac", ".aac": "audio/aac"}
    asset = Asset(
        media_type="AUDIO",
        relative_path=dest.relative_to(storage_root).as_posix(),
        original_filename=orig_name[:255],
        mime_type=mime_map.get(ext, "audio/wav"),
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        duration_ms=dur_ms,
        metadata_json={"project_id": project.id, "track_type": track_type},
    )
    db.add(asset)
    db.flush()

    track = AudioTrack(
        project_id=project.id,
        scene_id=scene_id,
        track_type=track_type,
        title=(title or Path(orig_name).stem).strip()[:255],
        provider="local_upload",
        model="user-provided",
        transcript_text="",
        asset_id=asset.id,
        duration_ms=dur_ms,
        volume_db=volume_db,
        start_offset_ms=0,
        ducking_enabled=(track_type in ("MUSIC", "AMBIENCE")),
        rights_note=(rights_note or "Người dùng tự tải lên (xác nhận có quyền sử dụng hợp pháp).").strip(),
        status="READY",
    )
    db.add(track)
    project.updated_at = _utcnow()
    db.commit()
    db.refresh(track)

    scenes = _get_project_scenes(db, project.id)
    return _serialize_track(track, {s.id: s for s in scenes})


def update_audio_track(
    db: Session,
    project_id: str,
    track_id: str,
    payload: AudioTrackUpdateRequest,
) -> AudioTrackResponse:
    project = _require_project(db, project_id)
    track = (
        db.query(AudioTrack)
        .filter(AudioTrack.id == track_id, AudioTrack.project_id == project.id)
        .first()
    )
    if not track:
        raise LookupError("Không tìm thấy track âm thanh yêu cầu.")
    if payload.title is not None:
        track.title = payload.title.strip()
    if payload.volume_db is not None:
        track.volume_db = payload.volume_db
    if payload.start_offset_ms is not None:
        track.start_offset_ms = payload.start_offset_ms
    if payload.ducking_enabled is not None:
        track.ducking_enabled = payload.ducking_enabled
    if payload.rights_note is not None:
        track.rights_note = payload.rights_note.strip()
    track.updated_at = _utcnow()
    db.commit()
    db.refresh(track)
    scenes = _get_project_scenes(db, project.id)
    return _serialize_track(track, {s.id: s for s in scenes})


def delete_audio_track(db: Session, project_id: str, track_id: str) -> None:
    _require_project(db, project_id)
    track = (
        db.query(AudioTrack)
        .filter(AudioTrack.id == track_id, AudioTrack.project_id == project_id)
        .first()
    )
    if not track:
        raise LookupError("Không tìm thấy track âm thanh yêu cầu.")
    db.delete(track)
    db.commit()


def upsert_subtitle_track(
    db: Session,
    project_id: str,
    payload: SubtitleUpsertRequest,
) -> SubtitleTrackResponse:
    project = _require_project(db, project_id)
    scenes = _get_project_scenes(db, project.id)

    content = payload.content_text or ""
    if payload.auto_generate_from_scenes or not content.strip():
        content = _build_srt_from_scenes(scenes)
    if not content.strip():
        raise ValueError("Chưa có nội dung phụ đề hoặc phân cảnh có lời thoại để tạo SRT.")

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    ext = ".ass" if payload.format == "ASS" else ".srt"
    dest = (project_dir / "subtitles" / f"subtitles_{payload.language}{ext}").resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    raw = content.encode("utf-8")
    dest.write_bytes(raw)

    asset = Asset(
        media_type="SUBTITLE",
        relative_path=dest.relative_to(storage_root).as_posix(),
        original_filename=dest.name,
        mime_type="text/plain; charset=utf-8",
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        metadata_json={"project_id": project.id, "language": payload.language, "format": payload.format},
    )
    db.add(asset)
    db.flush()

    existing = (
        db.query(SubtitleTrack)
        .filter(SubtitleTrack.project_id == project.id)
        .first()
    )
    if existing is None:
        existing = SubtitleTrack(
            project_id=project.id,
            language=payload.language,
            format=payload.format,
            content_text=content,
            asset_id=asset.id,
            burn_in=payload.burn_in,
        )
        db.add(existing)
    else:
        existing.language = payload.language
        existing.format = payload.format
        existing.content_text = content
        existing.asset_id = asset.id
        existing.burn_in = payload.burn_in
        existing.updated_at = _utcnow()

    db.commit()
    db.refresh(existing)
    return SubtitleTrackResponse(
        id=existing.id,
        project_id=existing.project_id,
        language=existing.language,
        format=existing.format,
        content_text=existing.content_text,
        asset_id=existing.asset_id,
        download_url=_asset_url(existing.asset_id),
        burn_in=existing.burn_in,
        updated_at=existing.updated_at,
    )


def estimate_render(db: Session, project_id: str, preset_key: str = "16:9_1080P") -> RenderEstimateResponse:
    project = _require_project(db, project_id)
    preset = RENDER_PRESETS.get(preset_key) or RENDER_PRESETS["16:9_1080P"]
    scenes = _get_project_scenes(db, project.id)
    selected_takes = {
        t.scene_id: t
        for t in db.query(VideoTake)
        .filter(VideoTake.project_id == project.id, VideoTake.status == "SELECTED")
        .all()
    }
    max_w, max_h = 0, 0
    total_dur_sec = 0
    for sc in scenes:
        take = selected_takes.get(sc.id)
        if take and take.width and take.height:
            max_w = max(max_w, take.width)
            max_h = max(max_h, take.height)
            total_dur_sec += max(1, int((take.duration_ms or sc.duration_sec * 1000) / 1000))
        else:
            if sc.selected_image_asset_id:
                asset = db.query(Asset).filter(Asset.id == sc.selected_image_asset_id).first()
                if asset and asset.width and asset.height:
                    max_w = max(max_w, asset.width)
                    max_h = max(max_h, asset.height)
            total_dur_sec += max(1, sc.duration_sec)

    will_upscale = bool(max_w > 0 and (preset.width > max_w or preset.height > max_h))
    src_res = f"{max_w}×{max_h}" if max_w > 0 else "Chưa có media gốc (dùng khung hình tạo tự động)"
    upscale_warning = (
        f"Độ phân giải mục tiêu ({preset.width}×{preset.height}) lớn hơn media gốc lớn nhất ({src_res}). "
        "FFmpeg sẽ phóng to (upscale) — sản phẩm xuất sẽ gắn nhãn 'Upscaled' rõ ràng."
        if will_upscale
        else None
    )

    tracks = db.query(AudioTrack).filter(AudioTrack.project_id == project.id).all()
    voice_count = sum(1 for t in tracks if t.track_type == "VOICEOVER")
    music_count = sum(1 for t in tracks if t.track_type in ("MUSIC", "SFX", "AMBIENCE"))
    has_sub = db.query(SubtitleTrack).filter(SubtitleTrack.project_id == project.id).count() > 0

    # Rough H.264 bitrate estimate (Mbps)
    mbps = 12.0 if preset.width >= 3840 else (4.5 if preset.width >= 1920 or preset.height >= 1920 else 2.2)
    est_mb = round((max(1, total_dur_sec) * mbps) / 8.0, 2)

    return RenderEstimateResponse(
        scenes_count=len(scenes),
        estimated_duration_sec=total_dur_sec,
        source_max_resolution=src_res,
        will_upscale=will_upscale,
        upscale_warning=upscale_warning,
        estimated_size_mb=est_mb,
        ffmpeg_available=bool(detect_ffmpeg().get("available")),
        voice_tracks_count=voice_count,
        music_tracks_count=music_count,
        has_subtitles=has_sub,
    )


def execute_render(
    db: Session,
    project_id: str,
    payload: RenderExecuteRequest,
) -> RenderOutputResponse:
    project = _require_project(db, project_id)
    ff = detect_ffmpeg()
    ffmpeg_bin = ff.get("ffmpeg_path")
    if not ffmpeg_bin:
        raise RuntimeError("Không phát hiện FFmpeg trên máy. Hãy cài đặt FFmpeg trước khi render video.")

    preset = RENDER_PRESETS.get(payload.preset)
    if not preset:
        raise ValueError(f"Preset render không hợp lệ: {payload.preset}")

    scenes = _get_project_scenes(db, project.id)
    if not scenes:
        raise ValueError("Dự án chưa có phân cảnh nào để render. Hãy tạo ít nhất 1 phân cảnh tại Studio phân cảnh.")

    estimate = estimate_render(db, project.id, preset.preset_key)
    selected_takes = {
        t.scene_id: t
        for t in db.query(VideoTake)
        .filter(VideoTake.project_id == project.id, VideoTake.status == "SELECTED")
        .all()
    }
    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id, AudioTrack.asset_id.isnot(None))
        .order_by(AudioTrack.created_at.asc())
        .all()
    )
    subtitle = (
        db.query(SubtitleTrack)
        .filter(SubtitleTrack.project_id == project.id)
        .order_by(SubtitleTrack.updated_at.desc())
        .first()
    )

    job = GenerationJob(
        project_id=project.id,
        job_type="FFMPEG_FINAL_RENDER",
        provider="ffmpeg_local",
        model=preset.preset_key,
        input_json={
            "preset": preset.preset_key,
            "scenes_count": len(scenes),
            "burn_subtitles": payload.burn_subtitles,
            "audio_ducking": payload.audio_ducking,
            "transition_type": payload.transition_type,
        },
        status=JobStatus.RUNNING.value,
        progress=10,
        started_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    db.add(JobEvent(job_id=job.id, event_type="STARTED", message=f"Bắt đầu render FFmpeg ({preset.label})."))
    db.commit()

    project_dir = ensure_project_storage(project.id)
    storage_root = ensure_storage_root().resolve()
    renders_dir = project_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = (renders_dir / f"_tmp_{uuid.uuid4().hex[:10]}").resolve()
    tmp_dir.mkdir(parents=True, exist_ok=True)

    logs: list[str] = []
    w, h, fps = preset.width, preset.height, int(preset.fps)
    scale_pad = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=#101216,fps={fps},format=yuv420p"
    )

    def _run_ff(args: list[str], step_label: str) -> None:
        proc = subprocess.run(
            [str(ffmpeg_bin), "-y", *args],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        tail = (proc.stderr or "").strip()[-1200:]
        logs.append(f"[{step_label}] rc={proc.returncode}\n{tail}")
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg thất bại ở bước '{step_label}': {tail[-400:]}")

    try:
        segment_paths: list[Path] = []
        for idx, sc in enumerate(scenes, start=1):
            seg_out = tmp_dir / f"seg_{idx:03d}.mp4"
            dur = max(1, int(sc.duration_sec))
            take = selected_takes.get(sc.id)
            vf = scale_pad
            if payload.transition_type == "FADE" and dur >= 2:
                fade_out_start = max(0.0, dur - 0.4)
                vf = f"{scale_pad},fade=t=in:st=0:d=0.35,fade=t=out:st={fade_out_start:.2f}:d=0.35"

            take_path: Path | None = None
            if take and take.asset_id:
                t_asset = db.query(Asset).filter(Asset.id == take.asset_id).first()
                if t_asset:
                    cand_p = resolve_storage_path(t_asset.relative_path)
                    if cand_p.exists():
                        take_path = cand_p

            img_path: Path | None = None
            if take_path is None and sc.selected_image_asset_id:
                i_asset = db.query(Asset).filter(Asset.id == sc.selected_image_asset_id).first()
                if i_asset:
                    cand_p = resolve_storage_path(i_asset.relative_path)
                    if cand_p.exists():
                        img_path = cand_p

            if take_path is not None:
                _run_ff(
                    [
                        "-i", str(take_path),
                        "-t", str(dur),
                        "-vf", vf,
                        "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        str(seg_out),
                    ],
                    f"scene_{idx}_video",
                )
            elif img_path is not None:
                _run_ff(
                    [
                        "-loop", "1",
                        "-t", str(dur),
                        "-i", str(img_path),
                        "-vf", vf,
                        "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                        str(seg_out),
                    ],
                    f"scene_{idx}_image",
                )
            else:
                _run_ff(
                    [
                        "-f", "lavfi",
                        "-i", f"color=c=#101216:s={w}x{h}:r={fps}:d={dur}",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                        str(seg_out),
                    ],
                    f"scene_{idx}_placeholder",
                )
            segment_paths.append(seg_out)

        # Concat all normalized video segments
        concat_list = tmp_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in segment_paths),
            encoding="utf-8",
        )
        video_only = tmp_dir / "video_concat.mp4"
        _run_ff(
            ["-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(video_only)],
            "concat_video",
        )

        # Build audio mix (Voiceover + optional Music/SFX with ducking)
        voice_paths: list[tuple[AudioTrack, Path]] = []
        bg_paths: list[tuple[AudioTrack, Path]] = []
        for tr in tracks:
            if not tr.asset_id:
                continue
            a_row = db.query(Asset).filter(Asset.id == tr.asset_id).first()
            if not a_row:
                continue
            p = resolve_storage_path(a_row.relative_path)
            if not p.exists():
                continue
            if tr.track_type == "VOICEOVER":
                voice_paths.append((tr, p))
            else:
                bg_paths.append((tr, p))

        mixed_audio: Path | None = None
        if voice_paths or bg_paths:
            inputs: list[str] = []
            filter_parts: list[str] = []
            voice_labels: list[str] = []
            bg_labels: list[str] = []
            in_idx = 0

            for tr, p in voice_paths:
                inputs.extend(["-i", str(p)])
                lbl = f"v{in_idx}"
                delay = max(0, int(tr.start_offset_ms))
                chain = f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={tr.volume_db}dB"
                if delay > 0:
                    chain += f",adelay={delay}|{delay}"
                chain += f"[{lbl}]"
                filter_parts.append(chain)
                voice_labels.append(f"[{lbl}]")
                in_idx += 1

            for tr, p in bg_paths:
                inputs.extend(["-i", str(p)])
                lbl = f"b{in_idx}"
                duck_db = tr.volume_db - (6.0 if (payload.audio_ducking and tr.ducking_enabled and voice_paths) else 0.0)
                delay = max(0, int(tr.start_offset_ms))
                chain = f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={duck_db}dB"
                if delay > 0:
                    chain += f",adelay={delay}|{delay}"
                chain += f"[{lbl}]"
                filter_parts.append(chain)
                bg_labels.append(f"[{lbl}]")
                in_idx += 1

            all_lbls = voice_labels + bg_labels
            if len(all_lbls) == 1:
                filter_parts.append(f"{all_lbls[0]}apad[aout]")
            else:
                filter_parts.append(
                    f"{''.join(all_lbls)}amix=inputs={len(all_lbls)}:duration=longest:dropout_transition=2,alimiter=limit=0.95,apad[aout]"
                )
            total_video_sec = sum(max(1, int(sc.duration_sec)) for sc in scenes)
            mixed_audio = tmp_dir / "mixed_audio.m4a"
            _run_ff(
                [
                    *inputs,
                    "-filter_complex", ";".join(filter_parts),
                    "-map", "[aout]",
                    "-t", str(total_video_sec),
                    "-c:a", "aac", "-b:a", "192k",
                    str(mixed_audio),
                ],
                "mix_audio",
            )

        # Final mux (with optional soft subtitle stream or burn-in)
        safe_preset_slug = preset.preset_key.lower().replace(":", "x")
        final_filename = f"render_{safe_preset_slug}_{uuid.uuid4().hex[:8]}.mp4"
        final_dest = (renders_dir / final_filename).resolve()

        sub_path: Path | None = None
        if subtitle and subtitle.asset_id:
            s_asset = db.query(Asset).filter(Asset.id == subtitle.asset_id).first()
            if s_asset:
                cand_s = resolve_storage_path(s_asset.relative_path)
                if cand_s.exists():
                    sub_path = cand_s

        mux_args: list[str] = ["-i", str(video_only)]
        if mixed_audio is not None:
            mux_args.extend(["-i", str(mixed_audio)])
        else:
            # Generate silent AAC track so every exported MP4 has clean A/V streams
            mux_args.extend(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"])

        if sub_path is not None and payload.burn_subtitles:
            # Copy subtitle file into tmp with simple ASCII filename for Windows FFmpeg filter path escaping
            safe_sub = tmp_dir / f"subs{sub_path.suffix}"
            shutil.copyfile(sub_path, safe_sub)
            escaped = safe_sub.as_posix().replace(":", "\\:")
            mux_args.extend(
                [
                    "-vf", f"subtitles='{escaped}'",
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k",
                    "-shortest",
                    "-movflags", "+faststart",
                    str(final_dest),
                ]
            )
            _run_ff(mux_args, "final_mux_burn_subs")
        elif sub_path is not None:
            mux_args.extend(
                [
                    "-i", str(sub_path),
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-map", "2:0",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k",
                    "-c:s", "mov_text",
                    "-metadata:s:s:0", f"language={subtitle.language if subtitle else 'vie'}",
                    "-shortest",
                    "-movflags", "+faststart",
                    str(final_dest),
                ]
            )
            _run_ff(mux_args, "final_mux_soft_subs")
        else:
            mux_args.extend(
                [
                    "-map", "0:v:0",
                    "-map", "1:a:0",
                    "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k",
                    "-shortest",
                    "-movflags", "+faststart",
                    str(final_dest),
                ]
            )
            _run_ff(mux_args, "final_mux")

        probe = media_service.probe_video(final_dest)
        size_bytes = final_dest.stat().st_size
        render_asset = Asset(
            media_type="VIDEO",
            relative_path=final_dest.relative_to(storage_root).as_posix(),
            original_filename=final_filename,
            mime_type="video/mp4",
            size_bytes=size_bytes,
            sha256=hashlib.sha256(final_dest.read_bytes()).hexdigest(),
            width=probe.width,
            height=probe.height,
            duration_ms=probe.duration_ms,
            metadata_json={"project_id": project.id, "preset": preset.preset_key, "upscaled": estimate.will_upscale},
        )
        db.add(render_asset)
        db.flush()

        thumb_asset_id: str | None = None
        thumb_dest = (project_dir / "thumbnails" / f"render_{uuid.uuid4().hex[:8]}.jpg").resolve()
        try:
            media_service.extract_thumbnail(final_dest, thumb_dest)
            if thumb_dest.exists():
                t_asset = Asset(
                    media_type="IMAGE",
                    relative_path=thumb_dest.relative_to(storage_root).as_posix(),
                    original_filename=thumb_dest.name,
                    mime_type="image/jpeg",
                    size_bytes=thumb_dest.stat().st_size,
                    width=probe.width,
                    height=probe.height,
                    metadata_json={"project_id": project.id, "role": "render_thumbnail"},
                )
                db.add(t_asset)
                db.flush()
                thumb_asset_id = t_asset.id
        except Exception:
            thumb_asset_id = None

        render_row = RenderOutput(
            project_id=project.id,
            job_id=job.id,
            title=(payload.title or f"{project.title} ({preset.preset_key})").strip()[:255],
            preset=preset.preset_key,
            aspect_ratio=preset.aspect_ratio,
            target_width=probe.width or preset.width,
            target_height=probe.height or preset.height,
            fps=probe.fps or preset.fps,
            source_max_resolution=estimate.source_max_resolution,
            upscaled=estimate.will_upscale,
            burn_subtitles=payload.burn_subtitles and sub_path is not None,
            audio_ducking=payload.audio_ducking,
            transition_type=payload.transition_type,
            asset_id=render_asset.id,
            thumbnail_asset_id=thumb_asset_id,
            duration_ms=probe.duration_ms,
            size_bytes=size_bytes,
            video_codec=probe.video_codec,
            audio_codec=probe.audio_codec,
            has_audio=probe.has_audio,
            ffmpeg_log="\n---\n".join(logs),
            status="SUCCEEDED",
            timeline_snapshot_json={
                "scenes_count": len(scenes),
                "voice_tracks": len(voice_paths),
                "bg_tracks": len(bg_paths),
                "has_subtitles": sub_path is not None,
            },
        )
        db.add(render_row)

        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"render_output_id": render_row.id, "size_bytes": size_bytes, "duration_ms": probe.duration_ms}
        db.add(JobEvent(job_id=job.id, event_type="SUCCEEDED", message=f"Render MP4 hoàn tất ({size_bytes} bytes)."))

        project.status = ProjectStatus.FINAL_REVIEW.value
        project.updated_at = _utcnow()
        db.commit()
        db.refresh(render_row)
        return _serialize_render(render_row, project)

    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = "FFMPEG_RENDER_ERROR"
        job.error_message = str(exc)
        job.completed_at = _utcnow()
        db.add(JobEvent(job_id=job.id, event_type="FAILED", message=str(exc)))
        db.commit()
        raise RuntimeError(str(exc)) from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def list_all_render_outputs(db: Session, project_id: str | None = None) -> list[RenderOutputResponse]:
    q = db.query(RenderOutput)
    if project_id:
        q = q.filter(RenderOutput.project_id == project_id)
    rows = q.order_by(RenderOutput.created_at.desc()).all()
    proj_map = {p.id: p for p in db.query(Project).all()}
    return [_serialize_render(r, proj_map.get(r.project_id)) for r in rows]


def delete_render_output(db: Session, render_id: str) -> None:
    row = db.query(RenderOutput).filter(RenderOutput.id == render_id).first()
    if not row:
        raise LookupError("Không tìm thấy video đã xuất yêu cầu.")
    db.delete(row)
    db.commit()
