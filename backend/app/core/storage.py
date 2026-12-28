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


def _is_runnable_executable(exe_path: Path) -> bool:
    import subprocess

    if not exe_path.is_file():
        return False
    try:
        proc = subprocess.run(
            [str(exe_path), "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def _resolve_configured_binary(raw_value: str | None, binary_stem: str) -> Path | None:
    if not raw_value or not raw_value.strip():
        return None
    cleaned = raw_value.strip().strip('"').strip("'")
    candidate = Path(cleaned)
    if candidate.is_dir():
        for name in (f"{binary_stem}.exe", binary_stem):
            nested = candidate / name
            if nested.is_file():
                return nested
        return None
    return candidate


def detect_ffmpeg() -> dict[str, object]:
    """
    Unified FFmpeg/FFprobe discovery (no system PATH mutation, no auto-download):
      1) Explicit FFMPEG_PATH (and optional FFPROBE_PATH) env var.
      2) Executable on current process PATH (shutil.which).
      3) Local installation fallbacks under %LOCALAPPDATA% (when present).
    Every resolved executable is verified to exist and run cleanly (`-version` exit 0).
    """
    import os

    ffmpeg_path: str | None = None
    ffprobe_path: str | None = None
    source = "NOT_FOUND"
    error_detail: str | None = None

    # 1. Explicit FFMPEG_PATH takes highest priority
    raw_ffmpeg_env = os.environ.get("FFMPEG_PATH")
    raw_ffprobe_env = os.environ.get("FFPROBE_PATH")
    if raw_ffmpeg_env and raw_ffmpeg_env.strip():
        cand_ff = _resolve_configured_binary(raw_ffmpeg_env, "ffmpeg")
        if cand_ff and _is_runnable_executable(cand_ff):
            ffmpeg_path = str(cand_ff.resolve())
            source = "FFMPEG_PATH"
            # Try explicit FFPROBE_PATH, then sibling in same directory, then PATH
            cand_fp = _resolve_configured_binary(raw_ffprobe_env, "ffprobe")
            if cand_fp and _is_runnable_executable(cand_fp):
                ffprobe_path = str(cand_fp.resolve())
            else:
                for name in ("ffprobe.exe", "ffprobe"):
                    sib = cand_ff.parent / name
                    if _is_runnable_executable(sib):
                        ffprobe_path = str(sib.resolve())
                        break
                if not ffprobe_path:
                    which_fp = shutil.which("ffprobe")
                    if which_fp and _is_runnable_executable(Path(which_fp)):
                        ffprobe_path = str(Path(which_fp).resolve())
        else:
            error_detail = f"FFMPEG_PATH được cấu hình không tồn tại hoặc không chạy được: {raw_ffmpeg_env}"
            return {
                "available": False,
                "ffmpeg_path": None,
                "ffprobe_path": None,
                "source": "FFMPEG_PATH_INVALID",
                "error": error_detail,
            }

    # 2. Search current process PATH
    if not ffmpeg_path:
        which_ff = shutil.which("ffmpeg")
        if which_ff and _is_runnable_executable(Path(which_ff)):
            ffmpeg_path = str(Path(which_ff).resolve())
            source = "PATH"
    if not ffprobe_path:
        which_fp = shutil.which("ffprobe")
        if which_fp and _is_runnable_executable(Path(which_fp)):
            ffprobe_path = str(Path(which_fp).resolve())

    # 3. Local installation fallback (does not hardcode personal absolute paths)
    if not ffmpeg_path or not ffprobe_path:
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            candidate_bins = [Path(local_appdata) / "Programs" / "ffmpeg" / "bin"]
            hermes_tools = Path(local_appdata) / "hermes" / "tools"
            if hermes_tools.exists():
                for child in sorted(hermes_tools.glob("ffmpeg-*"), reverse=True):
                    candidate_bins.append(child / "bin")
            for fallback_bin in candidate_bins:
                cand_ffmpeg = fallback_bin / "ffmpeg.exe"
                cand_ffprobe = fallback_bin / "ffprobe.exe"
                if not ffmpeg_path and _is_runnable_executable(cand_ffmpeg):
                    ffmpeg_path = str(cand_ffmpeg.resolve())
                    if source == "NOT_FOUND":
                        source = "LOCAL_FALLBACK"
                if not ffprobe_path and _is_runnable_executable(cand_ffprobe):
                    ffprobe_path = str(cand_ffprobe.resolve())
                if ffmpeg_path and ffprobe_path:
                    break

    available = bool(ffmpeg_path and ffprobe_path)
    if not available and not error_detail:
        error_detail = (
            "Không tìm thấy FFmpeg/FFprobe hợp lệ trên máy. "
            "Hãy cấu hình biến môi trường FFMPEG_PATH hoặc cài FFmpeg vào PATH."
        )
    return {
        "available": available,
        "ffmpeg_path": ffmpeg_path,
        "ffprobe_path": ffprobe_path,
        "source": source if available else "NOT_FOUND",
        "error": error_detail,
    }


def build_ffmpeg_subprocess_env(base_env: dict[str, str] | None = None) -> tuple[dict[str, str], dict[str, object]]:
    """
    Build an isolated subprocess env containing resolved FFMPEG_PATH / FFPROBE_PATH and prepending
    the resolved FFmpeg directory to PATH (handling Windows spaces safely without mutating system PATH).
    Raises RuntimeError if FFmpeg/FFprobe is unavailable.
    """
    import os

    ff_info = detect_ffmpeg()
    if not ff_info.get("available") or not ff_info.get("ffmpeg_path"):
        raise RuntimeError(str(ff_info.get("error") or "Không tìm thấy FFmpeg/FFprobe hợp lệ."))

    env = dict(base_env if base_env is not None else os.environ)
    ffmpeg_bin = Path(str(ff_info["ffmpeg_path"]))
    ffprobe_bin = Path(str(ff_info["ffprobe_path"])) if ff_info.get("ffprobe_path") else None

    env["FFMPEG_PATH"] = str(ffmpeg_bin)
    if ffprobe_bin:
        env["FFPROBE_PATH"] = str(ffprobe_bin)

    extra_dirs: list[str] = [str(ffmpeg_bin.parent)]
    if ffprobe_bin and str(ffprobe_bin.parent) not in extra_dirs:
        extra_dirs.append(str(ffprobe_bin.parent))

    local_appdata = env.get("LOCALAPPDATA")
    if local_appdata:
        node_dir = Path(local_appdata) / "Programs" / "nodejs"
        if node_dir.exists() and str(node_dir) not in extra_dirs:
            extra_dirs.append(str(node_dir))

    existing_path = env.get("PATH", "")
    env["PATH"] = os.pathsep.join(extra_dirs + ([existing_path] if existing_path else []))
    return env, ff_info
