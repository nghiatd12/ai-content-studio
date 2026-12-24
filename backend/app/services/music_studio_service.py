from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi import UploadFile
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.storage import ensure_project_storage, ensure_storage_root, resolve_storage_path
from app.models import (
    Approval,
    ApprovalState,
    ApprovalTargetType,
    Asset,
    AudioTrack,
    GenerationJob,
    JobStatus,
    MotionComposition,
    Project,
    ProviderCapability,
    SongProject,
    UsageLedger,
)
from app.providers.base import ProviderError, TextGenerationProvider
from app.providers.music_base import IMusicGenerationProvider, MusicGenerationRequestSpec
from app.providers.music_providers import (
    build_manual_music_arrangement,
    get_music_provider,
    list_active_music_provider_specs,
    list_disabled_paid_music_provider_specs,
)
from app.providers.narration_free_providers import list_free_narration_provider_specs
from app.schemas.music import (
    ApproveMusicStepRequest,
    AudioModeLiteral,
    FreeNarrationProviderItem,
    FreeOnlyPolicyStatus,
    GenerateLyricsRequest,
    GenerateMusicRequest,
    LyricLineTimingItem,
    LyricSectionItem,
    ManualMusicHandoffResponse,
    MusicProviderCatalogItem,
    MusicStudioWorkspaceResponse,
    MusicTimelinePayload,
    PasteLyricsRequest,
    SongProjectResponse,
    StructuredLyricsOutput,
    UpdateAudioModeRequest,
    UpdateLyricsRequest,
    UpdateTimelineRequest,
)
from app.schemas.remotion import MotionCompositionPayload, MotionMusicSyncSpec
from app.services import audio_analysis_service, remotion_service

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}

# Guardrail against artist voice cloning / copyrighted lyrics copying requests
IMITATION_PATTERNS = [
    re.compile(r"\b(giống giọng|bắt chước giọng|nhái giọng|clone giọng|voice of|in the voice of|sound like)\b", re.IGNORECASE),
    re.compile(r"\b(sao chép lời|copy lyrics|cover nguyên văn)\b", re.IGNORECASE),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _asset_url(asset_id: str | None) -> str | None:
    return f"/api/v1/assets/{asset_id}" if asset_id else None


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


def _compose_full_lyrics(sections: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for sec in sections:
        label = str(sec.get("label") or "Đoạn").strip()
        lines = [str(ln).strip() for ln in (sec.get("lines") or []) if str(ln).strip()]
        if lines:
            blocks.append(f"[{label}]\n" + "\n".join(lines))
    return "\n\n".join(blocks)


def _flatten_lyrics_lines(sections: list[dict[str, Any]]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for sec in sections:
        label = str(sec.get("label") or "").strip()
        for ln in sec.get("lines") or []:
            clean = str(ln).strip()
            if clean:
                out.append((label, clean))
    return out


def _check_originality_guard(text: str) -> dict[str, Any]:
    warnings: list[str] = []
    for pat in IMITATION_PATTERNS:
        m = pat.search(text or "")
        if m:
            warnings.append(
                f"Phát hiện cụm từ '{m.group(0)}' có nguy cơ bắt chước nghệ sĩ hoặc sao chép bản quyền."
            )
    return {
        "passed": len(warnings) == 0,
        "warnings": warnings,
        "policy": "Chỉ sáng tác lời và âm nhạc nguyên bản; không sao chép ca từ hay bắt chước giọng nghệ sĩ có thật.",
    }


def _get_or_create_song_project(db: Session, project: Project) -> SongProject:
    song = db.query(SongProject).filter(SongProject.project_id == project.id).first()
    if song:
        return song
    song = SongProject(
        project_id=project.id,
        title=project.title,
        genre="V-Pop / Modern Pop",
        mood="Truyền cảm hứng, hiện đại",
        vocal_style="Giọng nữ trong trẻo, giàu cảm xúc",
        tempo_bpm=108,
        musical_key="C Major",
        language=project.language or "vi",
        target_duration_sec=max(20, min(180, project.target_duration_sec or 45)),
        instrumental_only=False,
        lyrics_sections_json=[],
        full_lyrics_text="",
        music_prompt="",
        lyrics_approval_status="DRAFT",
        music_approval_status="DRAFT",
        version_no=1,
        versions_history_json=[],
        originality_check_json={"passed": True, "warnings": []},
        timeline_json=MusicTimelinePayload().model_dump(),
    )
    db.add(song)
    db.commit()
    db.refresh(song)
    return song


def _serialize_song_project(song: SongProject) -> SongProjectResponse:
    sections = [
        LyricSectionItem.model_validate(s) for s in (song.lyrics_sections_json or [])
    ]
    timeline = MusicTimelinePayload.model_validate(song.timeline_json or {})
    return SongProjectResponse(
        id=song.id,
        project_id=song.project_id,
        title=song.title,
        genre=song.genre,
        mood=song.mood,
        vocal_style=song.vocal_style,
        tempo_bpm=song.tempo_bpm,
        musical_key=song.musical_key,
        language=song.language,
        target_duration_sec=song.target_duration_sec,
        instrumental_only=song.instrumental_only,
        lyrics_sections=sections,
        full_lyrics_text=song.full_lyrics_text,
        music_prompt=song.music_prompt,
        lyrics_approval_status=song.lyrics_approval_status,
        music_approval_status=song.music_approval_status,
        version_no=song.version_no,
        versions_history=song.versions_history_json or [],
        originality_check=song.originality_check_json or {"passed": True, "warnings": []},
        selected_song_track_id=song.selected_song_track_id,
        timeline=timeline,
        updated_at=song.updated_at,
    )


def _serialize_audio_track(t: AudioTrack) -> dict[str, Any]:
    return {
        "id": t.id,
        "project_id": t.project_id,
        "track_type": t.track_type,
        "audio_role": getattr(t, "audio_role", None) or t.track_type,
        "title": t.title,
        "provider": t.provider,
        "model": t.model,
        "voice_id": t.voice_id,
        "audio_url": _asset_url(t.asset_id),
        "duration_ms": t.duration_ms,
        "volume_db": t.volume_db,
        "start_offset_ms": t.start_offset_ms,
        "ducking_enabled": t.ducking_enabled,
        "rights_note": t.rights_note,
        "bpm": getattr(t, "bpm", None),
        "waveform_peaks": getattr(t, "waveform_json", None) or [],
        "beat_markers_sec": getattr(t, "beat_markers_json", None) or [],
        "approval_status": getattr(t, "approval_status", "DRAFT") or "DRAFT",
        "created_at": t.created_at.isoformat(),
    }


def _serialize_provider_spec(sp: Any) -> MusicProviderCatalogItem:
    return MusicProviderCatalogItem(
        provider_key=sp.provider_key,
        display_name=sp.display_name,
        api_status=sp.api_status,
        cost_classification=sp.cost_classification,
        is_active_in_current_mode=sp.is_active_in_current_mode,
        disabled_reason=sp.disabled_reason,
        is_free=sp.is_free,
        requires_subscription=sp.requires_subscription,
        requires_prepaid_credits=sp.requires_prepaid_credits,
        requires_api_billing=sp.requires_api_billing,
        commercial_usage_allowed=sp.commercial_usage_allowed,
        download_allowed=sp.download_allowed,
        api_available=sp.api_available,
        supports_vocals=sp.supports_vocals,
        supports_instrumental=sp.supports_instrumental,
        supports_vietnamese_lyrics=sp.supports_vietnamese_lyrics,
        vietnamese_vocal_quality_note=sp.vietnamese_vocal_quality_note,
        supports_word_timestamps=sp.supports_word_timestamps,
        genres=sp.genres,
        max_duration_sec=sp.max_duration_sec,
        pricing_note=sp.pricing_note,
        commercial_rights_note=sp.commercial_rights_note,
        requires_paid_api=sp.requires_paid_api,
        default_model=sp.default_model,
        is_configured=sp.is_configured,
        credential_env_var=sp.credential_env_var,
        external_url=sp.external_url,
    )


def get_music_studio_workspace(db: Session, project_id: str) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    tracks = (
        db.query(AudioTrack)
        .filter(AudioTrack.project_id == project.id)
        .order_by(AudioTrack.created_at.desc())
        .all()
    )
    settings = get_settings()
    policy = FreeOnlyPolicyStatus(
        audio_mode=settings.audio_mode,
        allow_paid_providers=settings.allow_paid_providers,
        allow_paid_api_calls=settings.allow_paid_api_calls,
        enable_auto_billing=settings.enable_auto_billing,
        is_free_only=settings.is_free_only_audio,
    )
    active_providers = [_serialize_provider_spec(sp) for sp in list_active_music_provider_specs()]
    disabled_paid = [_serialize_provider_spec(sp) for sp in list_disabled_paid_music_provider_specs()]
    narration_providers = [
        FreeNarrationProviderItem(
            provider_key=np.provider_key,
            display_name=np.display_name,
            cost_classification=np.cost_classification,
            is_active_in_current_mode=np.is_active_in_current_mode,
            disabled_reason=np.disabled_reason,
            is_free=np.is_free,
            requires_subscription=np.requires_subscription,
            requires_prepaid_credits=np.requires_prepaid_credits,
            requires_api_billing=np.requires_api_billing,
            commercial_usage_allowed=np.commercial_usage_allowed,
            download_allowed=np.download_allowed,
            api_available=np.api_available,
            supports_vietnamese=np.supports_vietnamese,
            notes=np.notes,
        )
        for np in list_free_narration_provider_specs()
    ]
    audio_mode: AudioModeLiteral = (
        project.audio_mode if project.audio_mode in ("MUSIC_VIDEO", "NARRATION", "HYBRID") else "NARRATION"
    )  # type: ignore[assignment]
    return MusicStudioWorkspaceResponse(
        project_id=project.id,
        project_title=project.title,
        audio_mode=audio_mode,
        free_only_policy=policy,
        song_project=_serialize_song_project(song),
        audio_tracks=[_serialize_audio_track(t) for t in tracks],
        music_providers=active_providers,
        disabled_paid_providers=disabled_paid,
        narration_providers=narration_providers,
        copyright_notice=(
            "Chính sách FREE_ONLY & Bản quyền: Không phát sinh phí API. Nếu thử nghiệm Suno Free trên web, "
            "chỉ dùng cho thử nghiệm cá nhân phi thương mại; không scraping/automation và không bắt chước nghệ sĩ khác."
        ),
        tts_separation_notice=(
            "Tách biệt Giọng hát & Giọng đọc: Tuyệt đối KHÔNG dùng TTS để giả lập giọng hát. "
            "Trong chế độ FREE_ONLY, chỉ kích hoạt ManualMusicProvider, LocalAudioProvider, ManualVoiceRecordingProvider & ExternalTTSManualImportProvider."
        ),
    )


def update_project_audio_mode(
    db: Session, project_id: str, payload: UpdateAudioModeRequest
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    project.audio_mode = payload.audio_mode
    project.updated_at = _utcnow()
    db.commit()
    return get_music_studio_workspace(db, project_id)


def generate_song_lyrics(
    db: Session,
    project_id: str,
    payload: GenerateLyricsRequest,
    text_provider: TextGenerationProvider,
) -> SongProjectResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)

    theme_text = (payload.theme or (project.brief.topic if project.brief else "") or project.title).strip()
    guard = _check_originality_guard(f"{theme_text} {payload.vocal_style} {payload.custom_instruction or ''}")
    if not guard["passed"]:
        raise ValueError(
            "Yêu cầu bị từ chối bởi bộ lọc bản quyền: " + " ".join(guard["warnings"])
        )

    prompt = (
        f"Sáng tác một bài hát tiếng Việt 100% nguyên bản cho video âm nhạc:\n"
        f"- Chủ đề: {theme_text}\n"
        f"- Thể loại nhạc: {payload.genre}\n"
        f"- Cảm xúc: {payload.mood}\n"
        f"- Phong cách giọng hát: {payload.vocal_style}\n"
        f"- Tốc độ mục tiêu: {payload.tempo_bpm} BPM\n"
        f"- Thời lượng mục tiêu: ~{payload.target_duration_sec} giây\n"
        f"- Yêu cầu bổ sung: {payload.custom_instruction or 'Không có'}\n\n"
        "Yêu cầu bắt buộc:\n"
        "1. Chia rõ các đoạn cấu trúc (VD: Verse 1, Pre-Chorus, Chorus, Verse 2, Bridge, Outro) với section_id duy nhất.\n"
        "2. Mỗi câu hát tiếng Việt phải có nhịp điệu, gieo vần tự nhiên, giàu hình ảnh và đầy đủ dấu tiếng Việt.\n"
        "3. Tuyệt đối KHÔNG sao chép lời bài hát có sẵn và KHÔNG đề cập/bắt chước tên ca sĩ có thật.\n"
        "4. Viết thêm `music_prompt` bằng tiếng Anh chuyên nghiệp mô tả thể loại, nhạc cụ, hòa âm, cảm xúc và chất giọng (không nhắc tên nghệ sĩ thật) để dùng cho AI Music Generation."
    )
    system_instruction = (
        "Bạn là nhạc sĩ chuyên sáng tác ca khúc tiếng Việt hiện đại. "
        "Luôn trả về JSON đúng cấu trúc, lời hát mới 100%, chuẩn chính tả tiếng Việt."
    )

    job = GenerationJob(
        project_id=project.id,
        job_type="LYRICS_GENERATION",
        provider=text_provider.capabilities.provider_key,
        model="auto",
        status=JobStatus.RUNNING.value,
        input_json={"genre": payload.genre, "mood": payload.mood, "bpm": payload.tempo_bpm},
    )
    db.add(job)
    db.commit()

    try:
        ai_res = text_provider.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            response_schema=StructuredLyricsOutput,
            temperature=0.8,
        )
        out: StructuredLyricsOutput = ai_res.data
        job.model = ai_res.model
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        db.add(
            UsageLedger(
                project_id=project.id,
                job_id=job.id,
                provider=ai_res.provider,
                capability=ProviderCapability.TEXT.value,
                model=ai_res.model,
                input_tokens=ai_res.usage.input_tokens,
                output_tokens=ai_res.usage.output_tokens,
                total_tokens=ai_res.usage.total_tokens,
                billing_source="API_BILLING",
                estimated_cost_usd=None,
                price_source="UNCONFIGURED",
            )
        )
    except ProviderError as exc:
        job.status = JobStatus.FAILED.value
        job.error_code = exc.code
        job.error_message = exc.message
        job.completed_at = _utcnow()
        db.commit()
        raise

    # Save previous version snapshot if lyrics already existed
    history = list(song.versions_history_json or [])
    if song.lyrics_sections_json:
        history.append(
            {
                "version_no": song.version_no,
                "title": song.title,
                "genre": song.genre,
                "mood": song.mood,
                "vocal_style": song.vocal_style,
                "tempo_bpm": song.tempo_bpm,
                "music_prompt": song.music_prompt,
                "sections": song.lyrics_sections_json,
                "saved_at": _utcnow().isoformat(),
            }
        )
        song.version_no += 1

    sections_dicts = [s.model_dump() for s in out.sections]
    song.title = out.suggested_title or song.title or project.title
    song.genre = payload.genre
    song.mood = payload.mood
    song.vocal_style = payload.vocal_style
    song.tempo_bpm = out.suggested_bpm or payload.tempo_bpm
    song.musical_key = out.musical_key or "C Major"
    song.language = payload.language
    song.target_duration_sec = payload.target_duration_sec
    song.instrumental_only = payload.instrumental_only
    song.lyrics_sections_json = sections_dicts
    song.full_lyrics_text = _compose_full_lyrics(sections_dicts)
    song.music_prompt = out.music_prompt
    song.lyrics_approval_status = "DRAFT"
    song.versions_history_json = history[-10:]
    song.originality_check_json = {
        "passed": True,
        "warnings": [],
        "note": out.originality_note,
    }
    db.commit()
    db.refresh(song)
    return _serialize_song_project(song)


def update_song_lyrics(
    db: Session, project_id: str, payload: UpdateLyricsRequest
) -> SongProjectResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)

    if payload.restore_version_no is not None:
        match = next(
            (v for v in (song.versions_history_json or []) if v.get("version_no") == payload.restore_version_no),
            None,
        )
        if not match:
            raise LookupError(f"Không tìm thấy phiên bản lời bài hát v{payload.restore_version_no}.")
        song.title = match.get("title", song.title)
        song.genre = match.get("genre", song.genre)
        song.mood = match.get("mood", song.mood)
        song.vocal_style = match.get("vocal_style", song.vocal_style)
        song.tempo_bpm = int(match.get("tempo_bpm", song.tempo_bpm))
        song.music_prompt = match.get("music_prompt", song.music_prompt)
        song.lyrics_sections_json = match.get("sections", [])
        song.full_lyrics_text = _compose_full_lyrics(song.lyrics_sections_json)
        song.lyrics_approval_status = "DRAFT"
        song.version_no += 1
        db.commit()
        db.refresh(song)
        return _serialize_song_project(song)

    guard = _check_originality_guard(f"{payload.music_prompt or ''} {payload.vocal_style or ''}")
    if not guard["passed"]:
        raise ValueError("Nội dung vi phạm quy tắc nguyên bản: " + " ".join(guard["warnings"]))

    if payload.title is not None:
        song.title = payload.title.strip()
    if payload.genre is not None:
        song.genre = payload.genre
    if payload.mood is not None:
        song.mood = payload.mood
    if payload.vocal_style is not None:
        song.vocal_style = payload.vocal_style
    if payload.tempo_bpm is not None:
        song.tempo_bpm = payload.tempo_bpm
    if payload.musical_key is not None:
        song.musical_key = payload.musical_key
    if payload.target_duration_sec is not None:
        song.target_duration_sec = payload.target_duration_sec
    if payload.instrumental_only is not None:
        song.instrumental_only = payload.instrumental_only
    if payload.music_prompt is not None:
        song.music_prompt = payload.music_prompt
    if payload.sections is not None:
        song.lyrics_sections_json = [s.model_dump() for s in payload.sections]
        song.full_lyrics_text = _compose_full_lyrics(song.lyrics_sections_json)

    song.lyrics_approval_status = "DRAFT"
    song.originality_check_json = guard
    db.commit()
    db.refresh(song)
    return _serialize_song_project(song)


def approve_song_lyrics(
    db: Session, project_id: str, payload: ApproveMusicStepRequest
) -> SongProjectResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    if not song.instrumental_only and not song.full_lyrics_text.strip():
        raise ValueError("Vui lòng sáng tác hoặc nhập lời bài hát trước khi phê duyệt.")

    song.lyrics_approval_status = "APPROVED"
    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.SCRIPT.value,
            target_id=song.id,
            state=ApprovalState.APPROVED.value,
            user_note=payload.user_note or "Phê duyệt lời bài hát tiếng Việt",
        )
    )
    db.commit()
    db.refresh(song)
    return _serialize_song_project(song)


def _store_and_analyze_music_bytes(
    db: Session,
    *,
    project: Project,
    song: SongProject,
    audio_bytes: bytes,
    orig_filename: str,
    mime_type: str,
    audio_role: str,
    title: str,
    provider: str,
    model: str | None,
    rights_note: str,
    provider_timings: list[dict[str, Any]] | None = None,
) -> tuple[AudioTrack, MusicTimelinePayload]:
    project_dir = ensure_project_storage(project.id)
    audio_dir = project_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(orig_filename).suffix.lower() or ".wav"
    out_path = audio_dir / f"song_{uuid.uuid4().hex[:10]}{ext}"
    out_path.write_bytes(audio_bytes)

    analysis = audio_analysis_service.analyze_audio_file(out_path)
    storage_root = ensure_storage_root()
    rel_path = out_path.relative_to(storage_root).as_posix()
    asset = Asset(
        media_type="AUDIO",
        relative_path=rel_path,
        original_filename=orig_filename,
        mime_type=mime_type,
        size_bytes=len(audio_bytes),
        sha256=hashlib.sha256(audio_bytes).hexdigest(),
        duration_ms=analysis.duration_ms,
        metadata_json={"project_id": project.id, "audio_role": audio_role, "bpm": analysis.estimated_bpm},
    )
    db.add(asset)
    db.flush()

    track_type = (
        "MUSIC"
        if audio_role in ("INSTRUMENTAL", "MUSIC")
        else ("SFX" if audio_role == "SFX" else audio_role)
    )
    track = AudioTrack(
        project_id=project.id,
        track_type=track_type,
        audio_role=audio_role,
        title=title,
        provider=provider,
        model=model,
        transcript_text=song.full_lyrics_text if audio_role in ("SONG_FULL", "SONG_VOCAL") else "",
        asset_id=asset.id,
        duration_ms=analysis.duration_ms,
        volume_db=0.0 if audio_role in ("SONG_FULL", "SONG_VOCAL", "VOICEOVER") else -12.0,
        ducking_enabled=audio_role in ("INSTRUMENTAL", "MUSIC"),
        rights_note=rights_note,
        bpm=analysis.estimated_bpm,
        waveform_json=analysis.waveform_peaks,
        beat_markers_json=analysis.beat_markers_sec,
        approval_status="DRAFT",
        status="READY",
    )
    db.add(track)
    db.flush()

    # Build honest timeline: PROVIDER_SYNCED only when provider gave real timestamps; otherwise AUDIO_ANALYSIS_DRAFT
    existing_tl = MusicTimelinePayload.model_validate(song.timeline_json or {})
    if provider_timings:
        timing_source: Any = "PROVIDER_SYNCED"
        timings = [LyricLineTimingItem.model_validate(item) for item in provider_timings]
    else:
        flat_lines = _flatten_lyrics_lines(song.lyrics_sections_json or [])
        draft_dicts = audio_analysis_service.build_draft_lyrics_timings(flat_lines, analysis)
        timing_source = "AUDIO_ANALYSIS_DRAFT" if draft_dicts else "UNSYNCED"
        timings = [LyricLineTimingItem.model_validate(item) for item in draft_dicts]

    timeline = MusicTimelinePayload(
        timing_source=timing_source,
        estimated_bpm=analysis.estimated_bpm,
        duration_ms=analysis.duration_ms,
        sample_rate=analysis.sample_rate,
        channels=analysis.channels,
        audio_codec=analysis.audio_codec,
        analyzer_engine=analysis.analyzer_engine,
        waveform_peaks=analysis.waveform_peaks,
        onset_markers_sec=analysis.onset_markers_sec,
        beat_markers_sec=analysis.beat_markers_sec,
        segments=analysis.segments,
        lyrics_timings=timings,
        scene_sync_markers=existing_tl.scene_sync_markers,
        hybrid_segments=existing_tl.hybrid_segments,
    )

    if audio_role in ("SONG_FULL", "SONG_VOCAL", "INSTRUMENTAL"):
        song.selected_song_track_id = track.id
        song.music_approval_status = "DRAFT"
        song.timeline_json = timeline.model_dump()

    db.commit()
    db.refresh(track)
    db.refresh(song)
    return track, timeline


def generate_song_audio(
    db: Session,
    project_id: str,
    payload: GenerateMusicRequest,
    music_provider_resolver: Callable[[str], IMusicGenerationProvider] = get_music_provider,
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)

    provider = music_provider_resolver(payload.provider_key)
    if provider.spec.cost_classification == "PAID_DISABLED" or not provider.spec.is_active_in_current_mode:
        raise ProviderError(
            "PAID_PROVIDER_DISABLED",
            provider.spec.disabled_reason
            or "Nhà cung cấp này đang ở trạng thái PAID_DISABLED trong chế độ FREE_ONLY. Cần chuyển sang Paid Mode để sử dụng.",
            status_code=403,
        )

    if not payload.confirm_cost:
        raise ValueError("Cần xác nhận trước khi gọi nhà cung cấp tạo nhạc.")
    if not payload.confirm_original_rights:
        raise ValueError("Cần xác nhận nội dung lời bài hát là nguyên bản và không vi phạm bản quyền.")

    instrumental = (
        payload.instrumental_only
        if payload.instrumental_only is not None
        else song.instrumental_only
    )
    if not instrumental and song.lyrics_approval_status != "APPROVED":
        raise ValueError(
            "Vui lòng phê duyệt lời bài hát trước khi tạo bản nhạc có giọng hát."
        )

    job = GenerationJob(
        project_id=project.id,
        job_type="MUSIC_GENERATION",
        provider=provider.spec.provider_key,
        model=payload.model or provider.spec.default_model,
        status=JobStatus.RUNNING.value,
        input_json={
            "cost_classification": provider.spec.cost_classification,
            "genre": song.genre,
            "bpm": song.tempo_bpm,
            "instrumental_only": instrumental,
        },
    )
    db.add(job)
    db.commit()

    try:
        res = provider.generate_song(
            MusicGenerationRequestSpec(
                title=song.title or project.title,
                lyrics=song.full_lyrics_text,
                style_prompt=song.music_prompt or f"{song.genre}, {song.mood}",
                genre=song.genre,
                mood=song.mood,
                vocal_style=song.vocal_style,
                tempo_bpm=song.tempo_bpm,
                duration_sec=song.target_duration_sec,
                instrumental_only=instrumental,
                language=song.language or "vi",
                model=payload.model,
            )
        )
        audio_role = "INSTRUMENTAL" if instrumental else "SONG_FULL"
        track, _ = _store_and_analyze_music_bytes(
            db,
            project=project,
            song=song,
            audio_bytes=res.audio_bytes,
            orig_filename=f"{song.title or 'song'}{res.file_extension}",
            mime_type=res.mime_type,
            audio_role=audio_role,
            title=f"{song.title or project.title} ({res.provider})",
            provider=res.provider,
            model=res.model,
            rights_note=res.rights_note,
            provider_timings=res.lyrics_timings,
        )
        job.status = JobStatus.SUCCEEDED.value
        job.progress = 100
        job.completed_at = _utcnow()
        job.output_json = {"track_id": track.id, "duration_ms": track.duration_ms}
        db.add(
            UsageLedger(
                project_id=project.id,
                job_id=job.id,
                provider=res.provider,
                capability=ProviderCapability.AUDIO.value,
                model=res.model,
                billing_source="API_BILLING" if provider.spec.requires_paid_api else "SUBSCRIPTION_CREDITS",
                estimated_cost_usd=None if provider.spec.requires_paid_api else 0.0,
                actual_cost_usd=None if provider.spec.requires_paid_api else 0.0,
                price_source="UNCONFIGURED" if provider.spec.requires_paid_api else "SUBSCRIPTION_INCLUDED",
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

    return get_music_studio_workspace(db, project_id)


def import_song_audio(
    db: Session,
    project_id: str,
    file: UploadFile,
    *,
    audio_role: str = "SONG_FULL",
    title: str | None = None,
    rights_note: str | None = None,
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)

    orig_name = file.filename or "song.mp3"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTS:
        raise ValueError("Chỉ hỗ trợ định dạng âm thanh .mp3, .wav, .m4a, .aac, .ogg, .flac.")
    if not rights_note or not rights_note.strip():
        raise ValueError("Bắt buộc ghi rõ nguồn bản quyền (rights_note) khi nhập tệp nhạc.")

    data = file.file.read()
    if not data:
        raise ValueError("Tệp âm thanh tải lên bị rỗng.")

    mime = file.content_type or ("audio/mpeg" if ext == ".mp3" else "audio/wav")
    _store_and_analyze_music_bytes(
        db,
        project=project,
        song=song,
        audio_bytes=data,
        orig_filename=orig_name,
        mime_type=mime,
        audio_role=audio_role,
        title=(title or Path(orig_name).stem).strip(),
        provider="manual_music_import",
        model="user-commercial-import",
        rights_note=rights_note.strip(),
        provider_timings=None,
    )
    return get_music_studio_workspace(db, project_id)


def approve_song_music(
    db: Session, project_id: str, payload: ApproveMusicStepRequest
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    target_track_id = payload.track_id or song.selected_song_track_id
    if not target_track_id:
        raise ValueError("Chưa có bản nhạc nào được tạo hoặc nhập để phê duyệt.")

    track = (
        db.query(AudioTrack)
        .filter(AudioTrack.id == target_track_id, AudioTrack.project_id == project.id)
        .first()
    )
    if not track:
        raise LookupError("Không tìm thấy track âm thanh cần phê duyệt.")

    song.selected_song_track_id = track.id
    song.music_approval_status = "APPROVED"
    track.approval_status = "APPROVED"
    db.add(
        Approval(
            project_id=project.id,
            target_type=ApprovalTargetType.FINAL.value,
            target_id=track.id,
            state=ApprovalState.APPROVED.value,
            user_note=payload.user_note or "Phê duyệt bản nhạc trước khi dựng video",
        )
    )
    db.commit()
    return get_music_studio_workspace(db, project_id)


def analyze_track_timeline(
    db: Session, project_id: str, track_id: str | None = None
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    tid = track_id or song.selected_song_track_id
    if not tid:
        raise ValueError("Chưa có track âm thanh để phân tích sóng âm & nhịp beat.")

    track = db.query(AudioTrack).filter(AudioTrack.id == tid, AudioTrack.project_id == project.id).first()
    if not track or not track.asset_id:
        raise LookupError("Không tìm thấy tệp âm thanh của track đã chọn.")
    asset = db.query(Asset).filter(Asset.id == track.asset_id).first()
    if not asset:
        raise LookupError("Không tìm thấy tệp lưu trữ cục bộ.")

    local_path = resolve_storage_path(asset.relative_path)
    analysis = audio_analysis_service.analyze_audio_file(local_path)
    track.bpm = analysis.estimated_bpm
    track.duration_ms = analysis.duration_ms
    track.waveform_json = analysis.waveform_peaks
    track.beat_markers_json = analysis.beat_markers_sec

    existing = MusicTimelinePayload.model_validate(song.timeline_json or {})
    flat_lines = _flatten_lyrics_lines(song.lyrics_sections_json or [])
    draft_dicts = audio_analysis_service.build_draft_lyrics_timings(flat_lines, analysis)
    timeline = MusicTimelinePayload(
        timing_source="AUDIO_ANALYSIS_DRAFT" if draft_dicts else "UNSYNCED",
        estimated_bpm=analysis.estimated_bpm,
        duration_ms=analysis.duration_ms,
        sample_rate=analysis.sample_rate,
        channels=analysis.channels,
        audio_codec=analysis.audio_codec,
        analyzer_engine=analysis.analyzer_engine,
        waveform_peaks=analysis.waveform_peaks,
        onset_markers_sec=analysis.onset_markers_sec,
        beat_markers_sec=analysis.beat_markers_sec,
        segments=analysis.segments,
        lyrics_timings=[LyricLineTimingItem.model_validate(d) for d in draft_dicts],
        scene_sync_markers=existing.scene_sync_markers,
        hybrid_segments=existing.hybrid_segments,
    )
    song.selected_song_track_id = track.id
    song.timeline_json = timeline.model_dump()
    db.commit()
    return get_music_studio_workspace(db, project_id)


def update_music_timeline(
    db: Session, project_id: str, payload: UpdateTimelineRequest
) -> MusicStudioWorkspaceResponse:
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    tl = MusicTimelinePayload.model_validate(song.timeline_json or {})

    tl.timing_source = payload.timing_source
    if payload.estimated_bpm is not None:
        tl.estimated_bpm = payload.estimated_bpm
    if payload.beat_markers_sec is not None:
        tl.beat_markers_sec = payload.beat_markers_sec
    if payload.lyrics_timings is not None:
        tl.lyrics_timings = payload.lyrics_timings
    if payload.scene_sync_markers is not None:
        tl.scene_sync_markers = payload.scene_sync_markers
    if payload.hybrid_segments is not None:
        tl.hybrid_segments = payload.hybrid_segments

    song.timeline_json = tl.model_dump()
    db.commit()
    return get_music_studio_workspace(db, project_id)


def build_manual_handoff(db: Session, project_id: str) -> ManualMusicHandoffResponse:
    """FREE_WEB_MANUAL: Prepare complete Google AI Studio lyrics prompt & ManualMusicProvider arrangement export."""
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    topic = (project.brief.topic if project.brief else "") or project.title

    pkg = build_manual_music_arrangement(
        title=song.title or project.title,
        genre=song.genre,
        mood=song.mood,
        vocal_style=song.vocal_style,
        tempo_bpm=song.tempo_bpm,
        musical_key=song.musical_key,
        instrumental_only=song.instrumental_only,
        lyrics_text=song.full_lyrics_text,
        custom_style_prompt=song.music_prompt,
    )
    ai_studio_prompt = (
        f"Hãy sáng tác một bài hát tiếng Việt 100% nguyên bản (không sao chép bài hát hay bắt chước ca sĩ có thật):\n"
        f"- Chủ đề: {topic}\n"
        f"- Thể loại: {song.genre} | Cảm xúc: {song.mood} | Tốc độ: {song.tempo_bpm} BPM\n"
        f"- Giọng hát: {song.vocal_style}\n"
        f"- Thời lượng mục tiêu: ~{song.target_duration_sec} giây\n\n"
        f"Trả về theo đúng cấu trúc nhãn đoạn:\n"
        f"[Intro]\n...\n[Verse 1]\n...\n[Pre-Chorus]\n...\n[Chorus]\n...\n[Bridge]\n...\n[Outro]\n..."
    )
    return ManualMusicHandoffResponse(
        cost_classification="FREE_WEB_MANUAL",
        title=pkg["title"],
        genre=pkg["genre"],
        tempo_bpm=pkg["tempo_bpm"],
        mood=pkg["mood"],
        musical_key=pkg["musical_key"],
        suggested_instruments=pkg["suggested_instruments"],
        arrangement_description=pkg["arrangement_description"],
        music_prompt=pkg["music_prompt"],
        google_ai_studio_lyrics_prompt=ai_studio_prompt,
        export_text=pkg["export_text"],
        external_web_tools=pkg["external_web_tools"],
    )


def paste_structured_lyrics(
    db: Session, project_id: str, payload: PasteLyricsRequest
) -> SongProjectResponse:
    """FREE_LOCAL: Parse manually typed or pasted Google AI Studio lyrics into structured sections."""
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)

    guard = _check_originality_guard(f"{payload.raw_lyrics_text} {payload.music_prompt or ''}")
    if not guard["passed"]:
        raise ValueError("Lời bài hát vi phạm quy tắc nguyên bản: " + " ".join(guard["warnings"]))

    section_header_re = re.compile(r"^\s*\[?\s*(Intro|Verse(?:\s*\d+)?|Pre-Chorus|Chorus|Bridge|Outro|Hook)\s*\]?\s*:?\s*$", re.IGNORECASE)
    sections: list[dict[str, Any]] = []
    cur_label = "Verse 1"
    cur_lines: list[str] = []

    for raw_ln in payload.raw_lyrics_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        m = section_header_re.match(ln)
        if m:
            if cur_lines:
                sections.append(
                    {"section_id": f"sec-{len(sections) + 1}", "label": cur_label, "lines": cur_lines}
                )
                cur_lines = []
            cur_label = m.group(1).strip()
        else:
            cur_lines.append(ln)

    if cur_lines:
        sections.append(
            {"section_id": f"sec-{len(sections) + 1}", "label": cur_label, "lines": cur_lines}
        )

    if not sections:
        raise ValueError("Không tìm thấy câu lời bài hát hợp lệ trong văn bản đã dán.")

    history = list(song.versions_history_json or [])
    if song.lyrics_sections_json:
        history.append(
            {
                "version_no": song.version_no,
                "title": song.title,
                "genre": song.genre,
                "mood": song.mood,
                "vocal_style": song.vocal_style,
                "tempo_bpm": song.tempo_bpm,
                "music_prompt": song.music_prompt,
                "sections": song.lyrics_sections_json,
                "saved_at": _utcnow().isoformat(),
            }
        )
        song.version_no += 1

    if payload.title:
        song.title = payload.title.strip()
    if payload.music_prompt:
        song.music_prompt = payload.music_prompt.strip()
    song.lyrics_sections_json = sections
    song.full_lyrics_text = _compose_full_lyrics(sections)
    song.lyrics_approval_status = "DRAFT"
    song.versions_history_json = history[-10:]
    song.originality_check_json = guard
    db.commit()
    db.refresh(song)
    return _serialize_song_project(song)


def sync_music_to_remotion(db: Session, project_id: str) -> dict[str, Any]:
    """Push project audio_mode, approved song/narration tracks, DSP beat markers, waveform, and lyrics timings into Remotion."""
    project = _require_project(db, project_id)
    song = _get_or_create_song_project(db, project)
    rec = remotion_service._get_or_create_motion_record(db, project)
    comp = MotionCompositionPayload.model_validate(rec.composition_json)

    tl = MusicTimelinePayload.model_validate(song.timeline_json or {})
    audio_mode: Any = (
        project.audio_mode if project.audio_mode in ("MUSIC_VIDEO", "NARRATION", "HYBRID") else "NARRATION"
    )
    comp.audio_mode = audio_mode

    selected_track = None
    if song.selected_song_track_id:
        selected_track = db.query(AudioTrack).filter(AudioTrack.id == song.selected_song_track_id).first()

    if selected_track and selected_track.asset_id:
        comp.audio.song_url = _asset_url(selected_track.asset_id)
        comp.audio.song_volume = 1.0
        if audio_mode == "MUSIC_VIDEO":
            # In pure Music Video mode, song carries vocals + music — do NOT play TTS narration over singing!
            comp.audio.voiceover_url = None
            comp.audio.music_url = None

        # Match total scene duration cleanly to song duration
        if selected_track.duration_ms and selected_track.duration_ms > 0 and comp.scenes:
            target_sec = selected_track.duration_ms / 1000.0
            cur_sec = sum(s.duration_sec for s in comp.scenes)
            if cur_sec > 0:
                scale = target_sec / cur_sec
                for sc in comp.scenes:
                    sc.duration_sec = round(max(2.0, min(30.0, sc.duration_sec * scale)), 2)

    comp.music_sync = MotionMusicSyncSpec(
        enabled=audio_mode in ("MUSIC_VIDEO", "HYBRID"),
        bpm=float(tl.estimated_bpm or song.tempo_bpm or 108.0),
        beat_markers_sec=tl.beat_markers_sec,
        waveform_peaks=tl.waveform_peaks,
        visualizer_style="SPECTRUM_BARS" if audio_mode in ("MUSIC_VIDEO", "HYBRID") else "NONE",
        lyrics_style="KARAOKE_SWEEP",
        timing_source=tl.timing_source,
        lyrics_cues=[item.model_dump() for item in tl.lyrics_timings],
        hybrid_segments=[seg.model_dump() for seg in tl.hybrid_segments],
    )
    if audio_mode == "MUSIC_VIDEO" and tl.lyrics_timings:
        # Disable plain narration subtitles so LyricsAnimation owns the screen cleanly
        comp.subtitles.enabled = False

    rec.composition_json = comp.model_dump()
    rec.version_no += 1
    db.commit()
    db.refresh(rec)
    return remotion_service._serialize_record(rec).model_dump(mode="json")
