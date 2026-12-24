from __future__ import annotations

import hashlib
import logging
import shutil
import subprocess
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.core.storage import detect_ffmpeg, ensure_project_storage, ensure_storage_root
from app.models.entities import Project
from app.models.production import AudioTrack
from app.models.reference import Asset
from app.providers.local_vietnamese_tts import (
    KorvaTTSLocalProvider,
    ZeroTTSLocalProvider,
    get_tts_sidecar_manager,
    list_local_vietnamese_tts_providers,
)
from app.schemas.voice_studio import (
    AudioQACheckItem,
    AudioQAReportOut,
    LocalTTSSynthesizeRequest,
    PronunciationReviewRequest,
    VoiceStudioWorkspaceOut,
    VoiceTrackOut,
    VoiceTrackProcessRequest,
)

logger = logging.getLogger("ai_content_studio.services.voice_studio")


def _compute_waveform_peaks(samples: np.ndarray, num_bars: int = 64) -> list[float]:
    if len(samples) == 0:
        return [0.0] * num_bars
    chunk_size = max(1, len(samples) // num_bars)
    bars: list[float] = []
    for i in range(num_bars):
        seg = samples[i * chunk_size : (i + 1) * chunk_size]
        if len(seg) == 0:
            bars.append(0.0)
        else:
            rms = float(np.sqrt(np.mean(seg ** 2)))
            bars.append(round(min(1.0, rms * 2.4), 3))
    return bars


def run_audio_qa(
    wav_path: Path,
    pronunciation_status: str = "PENDING_REVIEW",
) -> tuple[AudioQAReportOut, list[float]]:
    """7-point local Audio QA using SoundFile + NumPy (Sample rate, Clipping, Silence,
    Peak level, Loudness/RMS, Duration, Pronunciation review)."""
    if not wav_path.exists() or wav_path.stat().st_size == 0:
        raise HTTPException(status_code=404, detail="Tệp âm thanh không tồn tại để kiểm tra Audio QA.")

    data, sr = sf.read(str(wav_path), always_2d=False)
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    data = data.astype(np.float32)

    dur = float(len(data) / float(sr)) if sr > 0 else 0.0
    abs_d = np.abs(data)
    peak = float(np.max(abs_d)) if len(data) else 0.0
    peak_dbfs = round(float(20.0 * np.log10(max(peak, 1e-7))), 2)
    rms = float(np.sqrt(np.mean(data ** 2))) if len(data) else 0.0
    rms_dbfs = round(float(20.0 * np.log10(max(rms, 1e-7))), 2)
    clipped = int(np.sum(abs_d >= 0.995))

    silence_thresh = 0.006
    silent_mask = abs_d < silence_thresh
    silence_ratio_pct = round(float(np.mean(silent_mask) * 100.0), 1) if len(data) else 100.0

    non_silent = np.where(~silent_mask)[0]
    if len(non_silent) > 0:
        lead_sil = round(float(non_silent[0] / float(sr)), 2)
        trail_sil = round(float((len(data) - 1 - non_silent[-1]) / float(sr)), 2)
    else:
        lead_sil = round(dur, 2)
        trail_sil = 0.0

    checks: list[AudioQACheckItem] = [
        AudioQACheckItem(
            check_key="sample_rate",
            label_vi="Tần số mẫu (Sample Rate)",
            status="PASS" if sr >= 22050 else "WARN",
            measured_value=f"{sr} Hz",
            detail_vi=f"Đạt chuẩn dựng video ({sr} Hz ≥ 22,050 Hz)." if sr >= 22050 else f"Tần số thấp ({sr} Hz), khuyến nghị ≥ 44.1 kHz.",
        ),
        AudioQACheckItem(
            check_key="clipping",
            label_vi="Chống méo/vỡ tiếng (Clipping)",
            status="PASS" if clipped == 0 else ("WARN" if clipped < 25 else "FAIL"),
            measured_value=f"{clipped} mẫu chạm ngưỡng",
            detail_vi="Không có mẫu âm thanh vỡ/clipping." if clipped == 0 else f"Phát hiện {clipped} mẫu chạm đỉnh 0 dBFS — nên chạy chuẩn hóa âm lượng.",
        ),
        AudioQACheckItem(
            check_key="silence",
            label_vi="Khoảng lặng đầu/cuối & tỉ lệ im lặng (Silence)",
            status="PASS" if silence_ratio_pct <= 55.0 and lead_sil <= 1.2 and trail_sil <= 1.5 else "WARN",
            measured_value=f"{silence_ratio_pct}% (đầu {lead_sil}s · cuối {trail_sil}s)",
            detail_vi=(
                "Tỉ lệ khoảng lặng tự nhiên hợp lý."
                if silence_ratio_pct <= 55.0 and lead_sil <= 1.2
                else "Có khoảng lặng thừa — có thể dùng công cụ Cắt gọn (Trim) trong Voice Studio."
            ),
        ),
        AudioQACheckItem(
            check_key="peak_level",
            label_vi="Mức đỉnh tín hiệu (Peak Level)",
            status="PASS" if -12.0 <= peak_dbfs <= -0.1 else "WARN",
            measured_value=f"{peak_dbfs} dBFS",
            detail_vi="Đỉnh tín hiệu nằm trong vùng an toàn broadcast." if -12.0 <= peak_dbfs <= -0.1 else f"Mức đỉnh {peak_dbfs} dBFS ngoài dải lý tưởng [-12, -0.1] dBFS.",
        ),
        AudioQACheckItem(
            check_key="loudness",
            label_vi="Độ lớn âm lượng trung bình (Loudness / RMS)",
            status="PASS" if -24.0 <= rms_dbfs <= -11.0 else "WARN",
            measured_value=f"{rms_dbfs} dBFS",
            detail_vi="Âm lượng thuyết minh rõ ràng, cân bằng tốt với nhạc nền." if -24.0 <= rms_dbfs <= -11.0 else f"Âm lượng trung bình {rms_dbfs} dBFS — khuyến nghị bật Chuẩn hóa -16 LUFS.",
        ),
        AudioQACheckItem(
            check_key="duration",
            label_vi="Thời lượng bản thu (Duration)",
            status="PASS" if dur >= 0.4 else "FAIL",
            measured_value=f"{dur:.2f} giây",
            detail_vi=f"Độ dài hợp lệ ({dur:.2f}s)." if dur >= 0.4 else "Tệp âm thanh quá ngắn hoặc rỗng!",
        ),
        AudioQACheckItem(
            check_key="pronunciation_review",
            label_vi="Kiểm duyệt phát âm tiếng Việt (Pronunciation Review)",
            status="PASS" if pronunciation_status == "APPROVED" else ("FAIL" if pronunciation_status == "NEEDS_EDIT" else "WARN"),
            measured_value=pronunciation_status,
            detail_vi=(
                "Người dùng đã nghe thử và duyệt phát âm."
                if pronunciation_status == "APPROVED"
                else "Hãy nghe thử bản thu để kiểm tra dấu tiếng Việt, số liệu và từ tiếng Anh trước khi duyệt."
            ),
        ),
    ]

    overall: str = "PASS"
    if any(c.status == "FAIL" for c in checks):
        overall = "FAIL"
    elif any(c.status == "WARN" for c in checks):
        overall = "WARN"

    report = AudioQAReportOut(
        overall_status=overall,
        sample_rate_hz=int(sr),
        duration_sec=round(dur, 3),
        peak_dbfs=peak_dbfs,
        rms_dbfs=rms_dbfs,
        clipped_samples=clipped,
        silence_ratio_pct=silence_ratio_pct,
        leading_silence_sec=lead_sil,
        trailing_silence_sec=trail_sil,
        pronunciation_status=pronunciation_status,
        checks=checks,
    )
    return report, _compute_waveform_peaks(data)


def _ffmpeg_process_wav(
    src_wav: Path,
    dst_wav: Path,
    *,
    trim_start_ms: int = 0,
    trim_end_ms: int | None = None,
    normalize_lufs: bool = True,
    target_lufs: float = -16.0,
    noise_reduction: bool = False,
) -> None:
    ff = detect_ffmpeg()
    ffmpeg_bin = ff.get("ffmpeg_path")
    if not ffmpeg_bin:
        raise HTTPException(status_code=503, detail="Không tìm thấy FFmpeg để xử lý âm thanh.")

    filters: list[str] = []
    if trim_start_ms > 0 or (trim_end_ms is not None and trim_end_ms > trim_start_ms):
        start_s = trim_start_ms / 1000.0
        if trim_end_ms is not None and trim_end_ms > trim_start_ms:
            end_s = trim_end_ms / 1000.0
            filters.append(f"atrim=start={start_s:.3f}:end={end_s:.3f},asetpts=PTS-STARTPTS")
        else:
            filters.append(f"atrim=start={start_s:.3f},asetpts=PTS-STARTPTS")
    if noise_reduction:
        filters.append("highpass=f=75,afftdn=nf=-25")
    if normalize_lufs:
        filters.append(f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11")

    cmd = [str(ffmpeg_bin), "-y", "-i", str(src_wav)]
    if filters:
        cmd.extend(["-af", ",".join(filters)])
    cmd.extend(["-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90, check=False)
    if proc.returncode != 0 or not dst_wav.exists():
        ref = uuid.uuid4().hex[:12]
        logger.warning(
            "FFmpeg audio processing failed (ref=%s, returncode=%s): stderr_tail=%s",
            ref,
            proc.returncode,
            redact_secrets((proc.stderr or "").strip()[-2000:]),
        )
        raise HTTPException(
            status_code=500,
            detail=f"FFmpeg xử lý âm thanh thất bại. Xem log backend để biết chi tiết (mã tham chiếu: {ref}).",
        )


def _track_to_out(db: Session, track: AudioTrack) -> VoiceTrackOut:
    asset = track.asset or (db.get(Asset, track.asset_id) if track.asset_id else None)
    meta = dict((asset.metadata_json if asset else {}) or {})
    qa_raw = meta.get("audio_qa")
    qa_obj = AudioQAReportOut.model_validate(qa_raw) if isinstance(qa_raw, dict) else None
    return VoiceTrackOut(
        id=track.id,
        project_id=track.project_id,
        scene_id=track.scene_id,
        track_type=track.track_type,
        title=track.title,
        voice_id=track.voice_id,
        provider=track.provider,
        model=track.model,
        transcript_text=track.transcript_text,
        asset_id=track.asset_id,
        audio_url=f"/api/v1/assets/{track.asset_id}" if track.asset_id else None,
        duration_ms=track.duration_ms,
        volume_db=track.volume_db,
        ducking_enabled=track.ducking_enabled,
        rights_note=track.rights_note,
        approval_status=track.approval_status,
        waveform=list(track.waveform_json or []),
        qa_report=qa_obj,
        sidecar_metrics=dict(meta.get("sidecar_metrics") or {}),
        created_at=track.created_at,
    )


def synthesize_local_vietnamese_voice(
    db: Session,
    project_id: str,
    payload: LocalTTSSynthesizeRequest,
) -> VoiceTrackOut:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    # Strict Narration-Only Guard (NEVER simulate singing with TTS!)
    if payload.intended_use == "SINGING":
        raise HTTPException(
            status_code=400,
            detail="TTS chỉ dùng cho GIỌNG ĐỌC / THUYẾT MINH, tuyệt đối không dùng TTS giả lập giọng hát! Hãy dùng Studio Nhạc (ManualMusicProvider) cho bài hát.",
        )

    final_text = (
        " ".join(s.strip() for s in payload.sentences if s.strip())
        if payload.sentences
        else payload.text.strip()
    )
    if not final_text:
        raise HTTPException(status_code=400, detail="Nội dung lời thuyết minh không được để trống.")

    storage_root = ensure_storage_root().resolve()
    audio_dir = ensure_project_storage(project_id) / "audio"
    raw_wav = audio_dir / f"tts_raw_{uuid.uuid4().hex[:10]}.wav"
    final_wav = audio_dir / f"tts_{payload.provider_key}_{uuid.uuid4().hex[:10]}.wav"

    if payload.provider_key == "korvatts_local":
        res = KorvaTTSLocalProvider().synthesize(
            text=final_text,
            out_wav_path=raw_wav,
            voice=payload.voice_id,
            speed=payload.speed,
        )
        license_note = "Tạo cục bộ 100% bằng KorvaTTS (Apache-2.0 · FREE_LOCAL · 0 USD API). Chỉ dùng cho thuyết minh."
        model_label = "KorvaTTS ONNX CPU (Apache-2.0)"
    else:
        res = ZeroTTSLocalProvider().synthesize(
            text=final_text,
            out_wav_path=raw_wav,
            voice=payload.voice_id,
            speed=payload.speed,
        )
        license_note = "Tạo cục bộ 100% bằng ZeroTTS (MIT · FREE_LOCAL · 0 USD API). Chỉ dùng cho thuyết minh."
        model_label = "ZeroTTS ONNX CPU (MIT)"

    try:
        if payload.auto_normalize and detect_ffmpeg().get("available"):
            _ffmpeg_process_wav(raw_wav, final_wav, normalize_lufs=True, target_lufs=-16.0)
            raw_wav.unlink(missing_ok=True)
        else:
            raw_wav.replace(final_wav)
    except Exception:
        if raw_wav.exists() and not final_wav.exists():
            raw_wav.replace(final_wav)

    qa_report, waveform = run_audio_qa(final_wav, pronunciation_status="PENDING_REVIEW")
    raw_bytes = final_wav.read_bytes()
    sha = hashlib.sha256(raw_bytes).hexdigest()
    dur_ms = int(round(qa_report.duration_sec * 1000))

    r0 = (res.get("results") or [{}])[0]
    sidecar_metrics = {
        "job_id": res.get("job_id"),
        "model_load_sec": res.get("model_load_sec"),
        "inference_sec": r0.get("inference_sec"),
        "rtf": r0.get("rtf"),
        "peak_rss_mb": res.get("peak_rss_mb"),
        "sample_rate": qa_report.sample_rate_hz,
    }

    db_asset = Asset(
        media_type="AUDIO",
        relative_path=final_wav.resolve().relative_to(storage_root).as_posix(),
        original_filename=final_wav.name,
        mime_type="audio/wav",
        size_bytes=len(raw_bytes),
        sha256=sha,
        duration_ms=dur_ms,
        metadata_json={
            "provider": payload.provider_key,
            "voice_id": res.get("voice") or payload.voice_id,
            "audio_qa": qa_report.model_dump(),
            "sidecar_metrics": sidecar_metrics,
        },
    )
    db.add(db_asset)
    db.flush()

    track = AudioTrack(
        project_id=project_id,
        scene_id=payload.scene_id,
        track_type="VOICEOVER",
        audio_role="VOICEOVER",
        title=payload.title.strip()[:255],
        voice_id=str(res.get("voice") or payload.voice_id),
        provider=payload.provider_key,
        model=model_label,
        transcript_text=final_text,
        asset_id=db_asset.id,
        duration_ms=dur_ms,
        volume_db=0.0,
        ducking_enabled=True,
        rights_note=license_note,
        waveform_json=waveform,
        approval_status="DRAFT",
        status="READY",
    )
    track.asset = db_asset
    db.add(track)
    db.commit()
    db.refresh(track)
    return _track_to_out(db, track)


def process_voice_track(
    db: Session,
    track_id: str,
    payload: VoiceTrackProcessRequest,
) -> VoiceTrackOut:
    track = db.get(AudioTrack, track_id)
    if not track or not track.asset_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy track âm thanh.")
    asset = db.get(Asset, track.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp âm thanh gốc.")

    storage_root = ensure_storage_root().resolve()
    src_path = storage_root / asset.relative_path
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="Tệp âm thanh gốc không tồn tại trên ổ đĩa.")

    out_dir = ensure_project_storage(track.project_id) / "audio"
    dst_wav = out_dir / f"edited_{uuid.uuid4().hex[:10]}.wav"
    _ffmpeg_process_wav(
        src_path,
        dst_wav,
        trim_start_ms=payload.trim_start_ms,
        trim_end_ms=payload.trim_end_ms,
        normalize_lufs=payload.normalize_lufs,
        target_lufs=payload.target_lufs,
        noise_reduction=payload.noise_reduction,
    )

    qa_report, waveform = run_audio_qa(dst_wav, pronunciation_status="PENDING_REVIEW")
    raw_bytes = dst_wav.read_bytes()
    dur_ms = int(round(qa_report.duration_sec * 1000))

    new_asset = Asset(
        media_type="AUDIO",
        relative_path=dst_wav.resolve().relative_to(storage_root).as_posix(),
        original_filename=dst_wav.name,
        mime_type="audio/wav",
        size_bytes=len(raw_bytes),
        sha256=hashlib.sha256(raw_bytes).hexdigest(),
        duration_ms=dur_ms,
        metadata_json={
            "source_track_id": track.id,
            "processing": payload.model_dump(),
            "audio_qa": qa_report.model_dump(),
        },
    )
    db.add(new_asset)
    db.flush()

    new_track = AudioTrack(
        project_id=track.project_id,
        scene_id=track.scene_id,
        track_type=track.track_type,
        audio_role=track.audio_role,
        title=(payload.new_title or f"{track.title} (Đã xử lý FFmpeg)").strip()[:255],
        voice_id=track.voice_id,
        provider=track.provider,
        model=track.model,
        transcript_text=track.transcript_text,
        asset_id=new_asset.id,
        duration_ms=dur_ms,
        volume_db=track.volume_db,
        ducking_enabled=track.ducking_enabled,
        rights_note=track.rights_note,
        waveform_json=waveform,
        approval_status="DRAFT",
        status="READY",
    )
    new_track.asset = new_asset
    db.add(new_track)
    db.commit()
    db.refresh(new_track)
    return _track_to_out(db, new_track)


def update_track_audio_qa_and_review(
    db: Session,
    track_id: str,
    payload: PronunciationReviewRequest | None = None,
) -> VoiceTrackOut:
    track = db.get(AudioTrack, track_id)
    if not track or not track.asset_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy track âm thanh.")
    asset = db.get(Asset, track.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp âm thanh.")

    wav_path = ensure_storage_root().resolve() / asset.relative_path
    pron_status = payload.pronunciation_status if payload else "PENDING_REVIEW"
    qa_report, waveform = run_audio_qa(wav_path, pronunciation_status=pron_status)

    meta = dict(asset.metadata_json or {})
    meta["audio_qa"] = qa_report.model_dump()
    if payload and payload.review_note:
        meta["pronunciation_review_note"] = payload.review_note
    asset.metadata_json = meta
    track.waveform_json = waveform
    if pron_status == "APPROVED":
        track.approval_status = "APPROVED"
    elif pron_status == "NEEDS_EDIT":
        track.approval_status = "DRAFT"
    db.commit()
    db.refresh(track)
    return _track_to_out(db, track)


def get_audacity_handoff_info(db: Session, track_id: str) -> dict[str, Any]:
    track = db.get(AudioTrack, track_id)
    if not track or not track.asset_id:
        raise HTTPException(status_code=404, detail="Không tìm thấy track âm thanh.")
    asset = db.get(Asset, track.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp âm thanh.")
    abs_path = (ensure_storage_root().resolve() / asset.relative_path).resolve()
    return {
        "track_id": track.id,
        "title": track.title,
        "local_wav_path": str(abs_path),
        "audacity_installed": bool(shutil.which("audacity")),
        "audacity_official_url": "https://www.audacityteam.org/",
        "instructions_vi": (
            "1. Mở Audacity (miễn phí) -> File -> Open tệp WAV cục bộ bên trên -> "
            "2. Chỉnh sửa lọc nhiễu/cắt ghép/EQ tùy ý -> 3. Export WAV 44.1 kHz PCM 16-bit -> "
            "4. Tải lại vào mục Nhập bản thu trong Voice Studio."
        ),
    }


def get_voice_studio_workspace(db: Session, project_id: str) -> VoiceStudioWorkspaceOut:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    settings = get_settings()
    tracks = db.scalars(
        select(AudioTrack)
        .where(AudioTrack.project_id == project_id)
        .order_by(AudioTrack.created_at.desc())
    ).all()

    return VoiceStudioWorkspaceOut(
        project_id=project_id,
        free_only_policy={
            "audio_mode": settings.audio_mode,
            "allow_paid_providers": settings.allow_paid_providers,
            "allow_paid_api_calls": settings.allow_paid_api_calls,
            "enable_auto_billing": settings.enable_auto_billing,
        },
        sidecar_health=get_tts_sidecar_manager().health(),
        providers=[asdict(p) for p in list_local_vietnamese_tts_providers()],
        audacity_workflow={
            "tool_name": "Audacity (Trình biên tập âm thanh mở rộng miễn phí)",
            "official_url": "https://www.audacityteam.org/",
            "installed_locally": bool(shutil.which("audacity")),
            "handoff_mode": "FILE_BASED_WAV_HANDOFF",
        },
        tracks=[_track_to_out(db, t) for t in tracks],
    )
