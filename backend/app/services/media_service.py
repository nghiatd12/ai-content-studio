from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.storage import detect_ffmpeg

logger = logging.getLogger("ai_content_studio.media")

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".mkv"}
ALLOWED_VIDEO_MIME_PREFIXES = ("video/", "application/octet-stream")


class MediaProcessingError(RuntimeError):
    """Raised when FFmpeg/FFprobe fails or input media is invalid."""


@dataclass(slots=True)
class VideoProbeResult:
    duration_ms: int
    width: int | None
    height: int | None
    fps: float | None
    video_codec: str | None
    audio_codec: str | None
    has_audio: bool
    format_name: str
    size_bytes: int
    raw: dict[str, Any]


@dataclass(slots=True)
class ExtractedKeyframe:
    path: Path
    timestamp_ms: int
    scene_score: float | None
    sha256: str
    size_bytes: int
    width: int | None
    height: int | None


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _require_ffmpeg_binaries() -> tuple[str, str]:
    info = detect_ffmpeg()
    ffmpeg_path = info.get("ffmpeg_path")
    ffprobe_path = info.get("ffprobe_path")
    if not info.get("available") or not isinstance(ffmpeg_path, str) or not isinstance(ffprobe_path, str):
        raise MediaProcessingError(
            "Không tìm thấy FFmpeg/FFprobe trên máy. Hãy cài đặt FFmpeg và thêm vào PATH trước khi phân tích video."
        )
    return ffmpeg_path, ffprobe_path


def _parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in ("0/0", "N/A"):
        return None
    if "/" in rate_str:
        num_s, den_s = rate_str.split("/", 1)
        try:
            num = float(num_s)
            den = float(den_s)
            return round(num / den, 2) if den > 0 else None
        except ValueError:
            return None
    try:
        return round(float(rate_str), 2)
    except ValueError:
        return None


def probe_video(video_path: Path) -> VideoProbeResult:
    _, ffprobe = _require_ffmpeg_binaries()
    if not video_path.exists():
        raise MediaProcessingError("Tệp video không tồn tại trên ổ đĩa cục bộ.")

    cmd = [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0:
        raise MediaProcessingError(
            f"FFprobe không thể đọc tệp video (tệp có thể bị hỏng hoặc sai định dạng): {proc.stderr.strip()[:300]}"
        )

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise MediaProcessingError("FFprobe trả về metadata không hợp lệ.") from exc

    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if video_stream is None:
        raise MediaProcessingError("Tệp tải lên không chứa luồng hình ảnh (video stream) hợp lệ.")

    duration_sec_raw = fmt.get("duration") or video_stream.get("duration") or "0"
    try:
        duration_ms = max(0, int(round(float(duration_sec_raw) * 1000)))
    except ValueError:
        duration_ms = 0

    fps = _parse_fps(video_stream.get("avg_frame_rate")) or _parse_fps(video_stream.get("r_frame_rate"))
    size_bytes = video_path.stat().st_size

    return VideoProbeResult(
        duration_ms=duration_ms,
        width=int(video_stream["width"]) if video_stream.get("width") else None,
        height=int(video_stream["height"]) if video_stream.get("height") else None,
        fps=fps,
        video_codec=video_stream.get("codec_name"),
        audio_codec=audio_stream.get("codec_name") if audio_stream else None,
        has_audio=audio_stream is not None,
        format_name=str(fmt.get("format_name") or ""),
        size_bytes=size_bytes,
        raw={"format": fmt, "stream_count": len(streams)},
    )


def generate_thumbnail(video_path: Path, output_path: Path, duration_ms: int) -> Path:
    ffmpeg, _ = _require_ffmpeg_binaries()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    seek_sec = min(max(duration_ms / 1000.0 * 0.12, 0.2), max(duration_ms / 1000.0 - 0.1, 0.0))
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{seek_sec:.2f}",
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-vf",
        "scale=640:-2",
        "-q:v",
        "3",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0 or not output_path.exists():
        # Retry from timestamp 0 for very short videos
        cmd_retry = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vframes",
            "1",
            "-vf",
            "scale=640:-2",
            "-q:v",
            "3",
            str(output_path),
        ]
        proc2 = subprocess.run(cmd_retry, capture_output=True, text=True, timeout=60, check=False)
        if proc2.returncode != 0 or not output_path.exists():
            raise MediaProcessingError(f"Không thể tạo ảnh thu nhỏ từ video: {proc2.stderr.strip()[:240]}")
    return output_path


def extract_audio_track(video_path: Path, output_path: Path) -> Path:
    ffmpeg, _ = _require_ffmpeg_binaries()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "64k",
        str(output_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    if proc.returncode != 0 or not output_path.exists():
        raise MediaProcessingError(f"Không thể trích xuất âm thanh bằng FFmpeg: {proc.stderr.strip()[:240]}")
    return output_path


def _extract_single_frame(ffmpeg: str, video_path: Path, ts_ms: int, out_path: Path) -> bool:
    sec = max(0.0, ts_ms / 1000.0)
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{sec:.3f}",
        "-i",
        str(video_path),
        "-vframes",
        "1",
        "-vf",
        "scale=768:-2",
        "-q:v",
        "4",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45, check=False)
    return proc.returncode == 0 and out_path.exists()


def _detect_scene_change_timestamps(ffmpeg: str, video_path: Path, threshold: float = 0.32) -> list[int]:
    """Use FFmpeg scene filter + showinfo to locate visual cut timestamps without decoding all frames to disk."""
    cmd = [
        ffmpeg,
        "-i",
        str(video_path),
        "-vf",
        f"select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    timestamps_ms: list[int] = []
    for match in re.finditer(r"pts_time:([0-9]+(?:\.[0-9]+)?)", proc.stderr):
        try:
            ms = int(round(float(match.group(1)) * 1000))
            timestamps_ms.append(ms)
        except ValueError:
            continue
    return timestamps_ms


def extract_scene_keyframes(
    video_path: Path,
    output_dir: Path,
    duration_ms: int,
    max_keyframes: int = 12,
) -> list[ExtractedKeyframe]:
    """Combine FFmpeg scene-change timestamps with bounded uniform sampling (never dumps every frame)."""
    ffmpeg, _ = _require_ffmpeg_binaries()
    output_dir.mkdir(parents=True, exist_ok=True)

    # Clear previous keyframes in dir before re-extracting
    for old in output_dir.glob("kf_*.jpg"):
        old.unlink(missing_ok=True)

    safe_duration = max(duration_ms, 1000)
    target_count = max(3, min(max_keyframes, max(3, int(safe_duration / 8000) + 2)))

    # 1. Detect real scene transitions
    detected = _detect_scene_change_timestamps(ffmpeg, video_path)
    min_gap_ms = max(800, int(safe_duration / (max_keyframes * 1.5)))

    selected_ms: list[int] = [min(300, safe_duration // 4)]
    for ts in detected:
        if ts >= safe_duration - 200:
            continue
        if all(abs(ts - prev) >= min_gap_ms for prev in selected_ms):
            selected_ms.append(ts)
        if len(selected_ms) >= max_keyframes:
            break

    # 2. Fill evenly if video has few hard cuts (e.g. talking head or smooth shot)
    if len(selected_ms) < target_count:
        step = safe_duration / (target_count + 1)
        for i in range(1, target_count + 1):
            candidate = int(round(step * i))
            if all(abs(candidate - prev) >= max(400, min_gap_ms // 2) for prev in selected_ms):
                selected_ms.append(candidate)
            if len(selected_ms) >= max_keyframes:
                break

    selected_ms = sorted(set(ts for ts in selected_ms if 0 <= ts <= safe_duration))[:max_keyframes]

    from PIL import Image

    results: list[ExtractedKeyframe] = []
    for idx, ts_ms in enumerate(selected_ms, start=1):
        out_file = output_dir / f"kf_{idx:03d}_{ts_ms}ms.jpg"
        ok = _extract_single_frame(ffmpeg, video_path, ts_ms, out_file)
        if not ok:
            continue
        width = height = None
        try:
            with Image.open(out_file) as im:
                width, height = im.size
        except Exception:
            pass
        results.append(
            ExtractedKeyframe(
                path=out_file,
                timestamp_ms=ts_ms,
                scene_score=1.0 if ts_ms in detected else None,
                sha256=compute_file_sha256(out_file),
                size_bytes=out_file.stat().st_size,
                width=width,
                height=height,
            )
        )
    return results


_SRT_TIME_RE = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})"
)


def parse_transcript_or_srt(raw_text: str) -> list[dict[str, Any]]:
    """Parse SRT/VTT subtitles into timestamped segments, or fallback to a single plain-text segment."""
    cleaned = raw_text.replace("\r\n", "\n").strip()
    if not cleaned:
        return []

    blocks = re.split(r"\n\s*\n", cleaned)
    segments: list[dict[str, Any]] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        time_line_idx = next((i for i, ln in enumerate(lines) if _SRT_TIME_RE.search(ln)), None)
        if time_line_idx is None:
            continue
        m = _SRT_TIME_RE.search(lines[time_line_idx])
        if not m:
            continue
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(g) for g in m.groups())
        start_ms = ((h1 * 3600 + m1 * 60 + s1) * 1000) + ms1
        end_ms = ((h2 * 3600 + m2 * 60 + s2) * 1000) + ms2
        text_part = " ".join(lines[time_line_idx + 1 :]).strip()
        if text_part:
            segments.append({"start_ms": start_ms, "end_ms": end_ms, "text": text_part})

    if segments:
        return segments

    return [{"start_ms": 0, "end_ms": 0, "text": cleaned}]
