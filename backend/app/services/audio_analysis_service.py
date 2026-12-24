from __future__ import annotations

import array
import json
import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.storage import detect_ffmpeg


@dataclass(slots=True)
class AudioSegmentItem:
    start_sec: float
    end_sec: float
    label: str  # ACTIVE | SILENCE
    energy: float


@dataclass(slots=True)
class AudioDSPAnalysis:
    duration_ms: int
    sample_rate: int
    channels: int
    audio_codec: str | None
    waveform_peaks: list[float]  # Normalized 0.0..1.0 RMS envelope
    onset_markers_sec: list[float]
    beat_markers_sec: list[float]
    estimated_bpm: float
    segments: list[dict[str, Any]] = field(default_factory=list)
    active_start_sec: float = 0.0
    active_end_sec: float = 0.0
    analyzer_engine: str = "FFmpeg + FFprobe + Librosa"


def _probe_audio_metadata(audio_path: Path, ffprobe_path: str) -> tuple[int | None, int, int, str | None]:
    proc = subprocess.run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        return None, 22050, 1, None
    try:
        data = json.loads(proc.stdout)
        streams = data.get("streams") or []
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None) or {}
        fmt = data.get("format") or {}
        dur_raw = fmt.get("duration") or audio_stream.get("duration")
        duration_ms = int(round(float(dur_raw) * 1000)) if dur_raw else None
        sr = int(audio_stream.get("sample_rate") or 22050)
        ch = int(audio_stream.get("channels") or 1)
        codec = audio_stream.get("codec_name")
        return duration_ms, sr, ch, codec
    except Exception:
        return None, 22050, 1, None


def analyze_audio_file(audio_path: Path, num_waveform_bins: int = 160) -> AudioDSPAnalysis:
    """100% local FREE_LOCAL DSP audio analyzer using FFprobe + FFmpeg + Python + Librosa.

    Extracts:
    - duration_ms, sample_rate, channels, audio_codec (FFprobe)
    - RMS waveform envelope (librosa.feature.rms)
    - Onset detection (librosa.onset.onset_detect)
    - Beat detection & BPM estimation (librosa.beat.beat_track)
    - Audio segmentation (librosa.effects.split)
    """
    ff = detect_ffmpeg()
    ffmpeg = ff.get("ffmpeg_path")
    ffprobe = ff.get("ffprobe_path")
    if not ffmpeg or not audio_path.exists():
        raise RuntimeError("Không tìm thấy FFmpeg hoặc tệp âm thanh cục bộ để phân tích.")

    probed_dur_ms, orig_sr, orig_channels, audio_codec = (
        _probe_audio_metadata(audio_path, str(ffprobe))
        if ffprobe
        else (None, 22050, 1, None)
    )

    analysis_sr = 22050
    proc = subprocess.run(
        [
            str(ffmpeg),
            "-loglevel",
            "error",
            "-i",
            str(audio_path),
            "-ac",
            "1",
            "-ar",
            str(analysis_sr),
            "-f",
            "s16le",
            "-",
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(
            f"FFmpeg không giải mã được tệp âm thanh: {proc.stderr.decode('utf-8', 'ignore')[:200]}"
        )

    samples_i16 = array.array("h")
    samples_i16.frombytes(proc.stdout[: len(proc.stdout) - (len(proc.stdout) % 2)])
    total_samples = len(samples_i16)
    duration_sec = total_samples / analysis_sr if total_samples > 0 else 0.0
    duration_ms = probed_dur_ms or max(250, int(round(duration_sec * 1000)))

    if total_samples < analysis_sr // 4:
        return AudioDSPAnalysis(
            duration_ms=duration_ms,
            sample_rate=orig_sr,
            channels=orig_channels,
            audio_codec=audio_codec,
            waveform_peaks=[0.1] * min(num_waveform_bins, 32),
            onset_markers_sec=[],
            beat_markers_sec=[0.0],
            estimated_bpm=100.0,
            segments=[{"start_sec": 0.0, "end_sec": round(duration_sec, 2), "label": "ACTIVE", "energy": 0.1}],
            active_start_sec=0.0,
            active_end_sec=max(0.5, round(duration_sec, 2)),
            analyzer_engine="FFmpeg + FFprobe",
        )

    bins = max(32, min(240, num_waveform_bins))

    # Primary path: Librosa real DSP
    try:
        import librosa
        import numpy as np

        y = np.frombuffer(samples_i16, dtype=np.int16).astype(np.float32) / 32768.0
        hop_length = 512

        # 1. RMS waveform envelope resampled to `bins`
        rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop_length)[0]
        if len(rms) > 0:
            idx_grid = np.linspace(0, len(rms) - 1, bins)
            binned = np.interp(idx_grid, np.arange(len(rms)), rms)
            max_rms = float(np.max(binned)) or 1.0
            waveform_peaks = [round(min(1.0, float(v) / max_rms), 4) for v in binned]
        else:
            waveform_peaks = [0.0] * bins

        # 2. Onset detection
        onset_env = librosa.onset.onset_strength(y=y, sr=analysis_sr, hop_length=hop_length)
        onset_frames = librosa.onset.onset_detect(
            onset_envelope=onset_env, sr=analysis_sr, hop_length=hop_length
        )
        onset_times = [round(float(t), 3) for t in librosa.frames_to_time(onset_frames, sr=analysis_sr, hop_length=hop_length)]

        # 3. Beat tracking & BPM estimation
        tempo_val, beat_frames = librosa.beat.beat_track(
            onset_envelope=onset_env, sr=analysis_sr, hop_length=hop_length
        )
        if hasattr(tempo_val, "__len__"):
            estimated_bpm = float(tempo_val[0]) if len(tempo_val) > 0 else 108.0
        else:
            estimated_bpm = float(tempo_val)
        if not math.isfinite(estimated_bpm) or estimated_bpm < 45.0 or estimated_bpm > 210.0:
            estimated_bpm = 108.0
        estimated_bpm = round(estimated_bpm, 1)

        beat_markers = [
            round(float(t), 3)
            for t in librosa.frames_to_time(beat_frames, sr=analysis_sr, hop_length=hop_length)
        ]
        if not beat_markers and onset_times:
            beat_markers = onset_times[:400]

        # 4. Audio segmentation (non-silent active intervals)
        intervals = librosa.effects.split(y, top_db=28, frame_length=2048, hop_length=hop_length)
        segments: list[dict[str, Any]] = []
        prev_end = 0.0
        for start_s, end_s in intervals:
            s_sec = round(float(start_s) / analysis_sr, 2)
            e_sec = round(float(end_s) / analysis_sr, 2)
            if s_sec - prev_end >= 0.4:
                segments.append(
                    {"start_sec": round(prev_end, 2), "end_sec": s_sec, "label": "SILENCE", "energy": 0.02}
                )
            seg_slice = y[start_s:end_s]
            seg_rms = float(np.sqrt(np.mean(seg_slice * seg_slice))) if len(seg_slice) > 0 else 0.1
            segments.append(
                {
                    "start_sec": s_sec,
                    "end_sec": e_sec,
                    "label": "ACTIVE",
                    "energy": round(min(1.0, seg_rms * 2.5), 3),
                }
            )
            prev_end = e_sec
        if duration_sec - prev_end >= 0.4:
            segments.append(
                {"start_sec": round(prev_end, 2), "end_sec": round(duration_sec, 2), "label": "SILENCE", "energy": 0.02}
            )

        active_segs = [seg for seg in segments if seg["label"] == "ACTIVE"]
        active_start_sec = active_segs[0]["start_sec"] if active_segs else 0.0
        active_end_sec = active_segs[-1]["end_sec"] if active_segs else round(duration_sec, 2)

        return AudioDSPAnalysis(
            duration_ms=duration_ms,
            sample_rate=orig_sr,
            channels=orig_channels,
            audio_codec=audio_codec,
            waveform_peaks=waveform_peaks,
            onset_markers_sec=onset_times[:600],
            beat_markers_sec=beat_markers[:600],
            estimated_bpm=estimated_bpm,
            segments=segments[:80],
            active_start_sec=active_start_sec,
            active_end_sec=active_end_sec,
            analyzer_engine=f"FFmpeg + FFprobe + Librosa {librosa.__version__}",
        )
    except Exception:
        # Pure-Python safe fallback if librosa is unavailable
        step = max(1, total_samples // bins)
        raw_peaks: list[float] = []
        for i in range(bins):
            st = i * step
            en = min(total_samples, st + step)
            acc = 0.0
            cnt = 0
            for s in samples_i16[st:en:4]:
                v = s / 32768.0
                acc += v * v
                cnt += 1
            raw_peaks.append(math.sqrt(acc / max(1, cnt)))
        max_p = max(raw_peaks) if raw_peaks else 1.0
        if max_p < 1e-6:
            max_p = 1.0
        waveform_peaks = [round(min(1.0, p / max_p), 4) for p in raw_peaks]
        return AudioDSPAnalysis(
            duration_ms=duration_ms,
            sample_rate=orig_sr,
            channels=orig_channels,
            audio_codec=audio_codec,
            waveform_peaks=waveform_peaks,
            onset_markers_sec=[],
            beat_markers_sec=[round(t * 0.5, 2) for t in range(int(duration_sec * 2))],
            estimated_bpm=120.0,
            segments=[{"start_sec": 0.0, "end_sec": round(duration_sec, 2), "label": "ACTIVE", "energy": 0.5}],
            active_start_sec=0.0,
            active_end_sec=round(duration_sec, 2),
            analyzer_engine="FFmpeg + FFprobe + Python DSP",
        )


def build_draft_lyrics_timings(
    lyrics_lines: list[tuple[str, str]],
    analysis: AudioDSPAnalysis,
) -> list[dict[str, object]]:
    """Build an honest AUDIO_ANALYSIS_DRAFT timing scaffold across active energy segments & beats.

    Never falsely claims exact vocal synchronization — user manually refines timings in Timeline Editor.
    """
    clean_lines = [(sec, ln.strip()) for sec, ln in lyrics_lines if ln.strip()]
    if not clean_lines:
        return []

    start_sec = analysis.active_start_sec
    end_sec = max(start_sec + 1.5, analysis.active_end_sec)
    total_span = end_sec - start_sec
    weights = [max(3, len(ln.split())) for _, ln in clean_lines]
    total_weight = sum(weights)
    beats = analysis.beat_markers_sec

    def _snap_to_beat(t: float) -> float:
        if not beats:
            return round(t, 2)
        nearest = min(beats, key=lambda b: abs(b - t))
        return round(nearest, 2) if abs(nearest - t) <= 0.25 else round(t, 2)

    timings: list[dict[str, object]] = []
    cursor = start_sec
    for idx, ((sec_label, line_text), w) in enumerate(zip(clean_lines, weights)):
        dur = max(1.0, (w / total_weight) * total_span)
        s_t = _snap_to_beat(cursor) if idx > 0 else round(cursor, 2)
        e_t = round(min(end_sec, cursor + dur - 0.06), 2)
        if e_t <= s_t + 0.35:
            e_t = round(s_t + 0.6, 2)
        timings.append(
            {
                "line_id": f"line-{idx + 1}",
                "section_label": sec_label,
                "text": line_text,
                "start_sec": s_t,
                "end_sec": e_t,
                "words": [],
            }
        )
        cursor += dur
    return timings
