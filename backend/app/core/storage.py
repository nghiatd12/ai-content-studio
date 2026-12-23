from __future__ import annotations

import re
import shutil
from pathlib import Path

from app.core.config import get_settings

PROJECT_SUBDIRS = (
    "source",
    "scripts",
    "research",
    "references",
    "keyframes",
    "images",
    "videos",
    "audio",
    "subtitles",
    "renders",
    "thumbnails",
)

REFERENCE_SUBDIRS = (
    "original",
    "audio",
    "transcript",
    "keyframes",
    "analysis",
)


def ensure_storage_root(root: Path | None = None) -> Path:
    base = root or get_settings().resolved_storage_root
    (base / "projects").mkdir(parents=True, exist_ok=True)
    (base / "reference-library").mkdir(parents=True, exist_ok=True)
    (base / "backups").mkdir(parents=True, exist_ok=True)
    return base


def ensure_project_storage(project_id: str, root: Path | None = None) -> Path:
    base = ensure_storage_root(root)
    safe_id = sanitize_segment(project_id)
    project_dir = base / "projects" / safe_id
    for sub in PROJECT_SUBDIRS:
        (project_dir / sub).mkdir(parents=True, exist_ok=True)
    return project_dir


def sanitize_segment(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", value.strip())
    return cleaned or "unnamed"


def get_storage_usage_bytes(root: Path | None = None) -> int:
    base = ensure_storage_root(root)
    total = 0
    for path in base.rglob("*"):
        if path.is_file():
            try:
                total += path.stat().st_size
            except OSError:
                continue
    return total


def ensure_reference_storage(reference_video_id: str, root: Path | None = None) -> Path:
    base = ensure_storage_root(root)
    safe_id = sanitize_segment(reference_video_id)
    ref_dir = base / "reference-library" / safe_id
    for sub in REFERENCE_SUBDIRS:
        (ref_dir / sub).mkdir(parents=True, exist_ok=True)
    return ref_dir


def resolve_storage_path(relative_path: str, root: Path | None = None) -> Path:
    base = ensure_storage_root(root).resolve()
    candidate = (base / relative_path).resolve()
    if base not in candidate.parents and candidate != base:
        raise ValueError("Đường dẫn tệp vượt ra ngoài thư mục lưu trữ cục bộ.")
    return candidate


def detect_ffmpeg() -> dict[str, object]:
    import os

    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    if not ffmpeg_path or not ffprobe_path:
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            fallback_bin = Path(local_appdata) / "Programs" / "ffmpeg" / "bin"
            cand_ffmpeg = fallback_bin / "ffmpeg.exe"
            cand_ffprobe = fallback_bin / "ffprobe.exe"
            if not ffmpeg_path and cand_ffmpeg.exists():
                ffmpeg_path = str(cand_ffmpeg)
            if not ffprobe_path and cand_ffprobe.exists():
                ffprobe_path = str(cand_ffprobe)
    return {
        "available": bool(ffmpeg_path and ffprobe_path),
        "ffmpeg_path": ffmpeg_path,
        "ffprobe_path": ffprobe_path,
    }
