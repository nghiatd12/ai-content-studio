from __future__ import annotations

import json
import logging
import subprocess
import sys
import tempfile
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.core.config import REPO_ROOT
from app.core.logging import redact_secrets

logger = logging.getLogger("ai_content_studio.providers.local_tts")

SIDECAR_SCRIPT = REPO_ROOT / "backend" / "app" / "workers" / "tts_sidecar.py"

GENERIC_HEALTH_ERROR_VI = "Không thể kiểm tra tiến trình sidecar TTS. Xem log backend để biết chi tiết."
_SAFE_SIDECAR_ERRORS: dict[str, tuple[int, str]] = {
    "INSUFFICIENT_RAM": (
        507,
        "Không đủ RAM trống để nạp model TTS cục bộ an toàn. Hãy đóng bớt ứng dụng rồi thử lại.",
    ),
}


def safe_sidecar_error(error_code: str, ref: str) -> tuple[int, str]:
    """Map a sidecar error code to a fixed client-safe (status, message).

    Never includes stderr, tracebacks, filesystem paths or exception text.
    """
    if error_code in _SAFE_SIDECAR_ERRORS:
        return _SAFE_SIDECAR_ERRORS[error_code]
    return (
        500,
        f"Lỗi tạo giọng đọc cục bộ. Xem log backend để biết chi tiết (mã tham chiếu: {ref}).",
    )


def _log_sidecar_failure(
    action: str, ref: str, *, returncode: int | None, parsed_error: Any, stderr: str | None
) -> None:
    """Log sidecar failure details internally only, with secrets redacted and size bounded."""
    logger.warning(
        "TTS sidecar %s failed (ref=%s, returncode=%s): error=%s stderr_tail=%s",
        action,
        ref,
        returncode,
        redact_secrets(str(parsed_error or ""))[:500],
        redact_secrets((stderr or "").strip()[-2000:]),
    )

KORVATTS_VOICES = [
    {"id": "bao_kim", "label": "Bảo Kim (Nữ · Chuẩn truyền cảm)", "gender": "F"},
    {"id": "khanh_vy", "label": "Khánh Vy (Nữ · Hiện đại, rõ chữ)", "gender": "F"},
    {"id": "ngoc_huyen", "label": "Ngọc Huyền (Nữ · Kể chuyện dịu nhẹ)", "gender": "F"},
    {"id": "phuong_linh", "label": "Phương Linh (Nữ · Thuyết minh nhanh)", "gender": "F"},
    {"id": "quynh_nhu", "label": "Quỳnh Như (Nữ · Miền Nam ấm áp)", "gender": "F"},
    {"id": "gia_bao", "label": "Gia Bảo (Nam · Thuyết minh rõ ràng)", "gender": "M"},
    {"id": "hoang_nam", "label": "Hoàng Nam (Nam · Trầm ấm tài liệu)", "gender": "M"},
    {"id": "huu_dat", "label": "Hữu Đạt (Nam · Tự nhiên đời thường)", "gender": "M"},
    {"id": "quang_huy", "label": "Quang Huy (Nam · Phóng sự năng lượng)", "gender": "M"},
    {"id": "thanh_phong", "label": "Thanh Phong (Nam · Điềm tĩnh)", "gender": "M"},
]

ZEROTTS_VOICES = [
    {"id": "baotrang", "label": "Bảo Trang (ZeroTTS · 48kHz)", "gender": "F"},
    {"id": "giahuy", "label": "Gia Huy (ZeroTTS · 48kHz)", "gender": "M"},
    {"id": "hamy", "label": "Hà My (ZeroTTS · 48kHz)", "gender": "F"},
    {"id": "huuduc", "label": "Hữu Đức (ZeroTTS · 48kHz)", "gender": "M"},
    {"id": "kimoanh", "label": "Kim Oanh (ZeroTTS · 48kHz)", "gender": "F"},
    {"id": "maichi", "label": "Mai Chi (ZeroTTS · 48kHz)", "gender": "F"},
    {"id": "quangminh", "label": "Quang Minh (ZeroTTS · 48kHz)", "gender": "M"},
    {"id": "tiendat", "label": "Tiến Đạt (ZeroTTS · 48kHz)", "gender": "M"},
]


@dataclass(slots=True)
class LocalTTSProviderDescriptor:
    provider_key: str
    class_name: str
    display_name: str
    tier: str  # PRIMARY | OPTIONAL | MANUAL_FALLBACK | PAID_DISABLED
    provider_category: str  # FREE_LOCAL | FREE_WEB_MANUAL | SUBSCRIPTION_INCLUDED | PAID_DISABLED
    license_name: str
    is_active: bool
    estimated_peak_ram_mb: int
    min_free_ram_mb: int
    sample_rate_hz: int
    avg_rtf_measured: float | None
    voices: list[dict[str, str]]
    notes_vi: str


class LocalTTSSidecarManager:
    """Runs local CPU Vietnamese TTS strictly inside an isolated subprocess.
    Enforces single generation job at a time, pre-flight RAM safety, timeout,
    explicit cancel, and guaranteed temporary file cleanup."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active_procs: dict[str, subprocess.Popen[str]] = {}

    def _python_exe(self) -> str:
        return sys.executable

    def health(self) -> dict[str, Any]:
        try:
            proc = subprocess.run(
                [self._python_exe(), str(SIDECAR_SCRIPT), "--action", "health"],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            _log_sidecar_failure("health", "health", returncode=None, parsed_error=type(exc).__name__, stderr="")
            return self._health_error()
        for line in (proc.stdout or "").splitlines():
            if line.startswith("TTS_SIDECAR_JSON:"):
                try:
                    data = json.loads(line[len("TTS_SIDECAR_JSON:"):])
                except json.JSONDecodeError:
                    break
                data["active_jobs"] = list(self._active_procs.keys())
                data["sidecar_mode"] = "ISOLATED_SUBPROCESS_LAZY_LOAD"
                return data
        _log_sidecar_failure("health", "health", returncode=proc.returncode, parsed_error=None, stderr=proc.stderr)
        return self._health_error()

    def _health_error(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error": GENERIC_HEALTH_ERROR_VI,
            "error_code": "TTS_SIDECAR_HEALTH_FAILED",
            "active_jobs": list(self._active_procs.keys()),
            "sidecar_mode": "ISOLATED_SUBPROCESS_LAZY_LOAD",
        }

    def cancel_job(self, job_id: str) -> bool:
        proc = self._active_procs.get(job_id)
        if not proc:
            return False
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        finally:
            self._active_procs.pop(job_id, None)
        return True

    def synthesize_to_wav(
        self,
        *,
        provider: str,
        text: str,
        out_wav_path: Path,
        voice: str,
        speed: float = 1.02,
        timeout_sec: int = 180,
        min_free_ram_mb: int = 600,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        if provider not in ("korvatts", "zerotts"):
            raise HTTPException(status_code=400, detail=f"Provider TTS cục bộ không hỗ trợ: {provider}")

        if not self._lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="Hệ thống chỉ chạy 1 tác vụ TTS cục bộ tại một thời điểm để bảo vệ RAM 16 GB. Vui lòng đợi tác vụ hiện tại xong hoặc bấm Hủy.",
            )

        jid = job_id or uuid.uuid4().hex[:12]
        tmp_text_file: Path | None = None
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
                tf.write(text.strip())
                tmp_text_file = Path(tf.name)

            cmd = [
                self._python_exe(),
                str(SIDECAR_SCRIPT),
                "--action",
                "synthesize",
                "--provider",
                provider,
                "--text-file",
                str(tmp_text_file),
                "--out",
                str(out_wav_path),
                "--voice",
                voice or "",
                "--speed",
                str(speed),
                "--threads",
                "4",
                "--min-free-ram-mb",
                str(min_free_ram_mb),
            ]
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            self._active_procs[jid] = proc
            try:
                stdout, stderr = proc.communicate(timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                self.cancel_job(jid)
                raise HTTPException(
                    status_code=504,
                    detail=f"Tác vụ TTS cục bộ vượt quá thời gian chờ ({timeout_sec}s) và đã được dừng an toàn.",
                )

            parsed: dict[str, Any] | None = None
            for line in (stdout or "").splitlines():
                if line.startswith("TTS_SIDECAR_JSON:"):
                    try:
                        parsed = json.loads(line[len("TTS_SIDECAR_JSON:"):])
                    except json.JSONDecodeError:
                        parsed = None

            if proc.returncode != 0 or not parsed or not parsed.get("ok"):
                error_code = str((parsed or {}).get("error_code") or "TTS_SIDECAR_FAILED")
                _log_sidecar_failure(
                    "synthesize",
                    jid,
                    returncode=proc.returncode,
                    parsed_error=(parsed or {}).get("error"),
                    stderr=stderr,
                )
                status_code, message = safe_sidecar_error(error_code, jid)
                raise HTTPException(status_code=status_code, detail=message)

            parsed["job_id"] = jid
            return parsed
        finally:
            self._active_procs.pop(jid, None)
            if tmp_text_file:
                tmp_text_file.unlink(missing_ok=True)
            self._lock.release()


_SIDECAR_MANAGER = LocalTTSSidecarManager()


def get_tts_sidecar_manager() -> LocalTTSSidecarManager:
    return _SIDECAR_MANAGER


class KorvaTTSLocalProvider:
    """PRIMARY local Vietnamese CPU TTS provider (Apache-2.0, ONNX Runtime, ~676 MB peak RSS, RTF 0.43x)."""

    provider_key = "korvatts_local"

    def synthesize(
        self,
        *,
        text: str,
        out_wav_path: Path,
        voice: str = "bao_kim",
        speed: float = 1.02,
        timeout_sec: int = 180,
    ) -> dict[str, Any]:
        return _SIDECAR_MANAGER.synthesize_to_wav(
            provider="korvatts",
            text=text,
            out_wav_path=out_wav_path,
            voice=voice,
            speed=speed,
            timeout_sec=timeout_sec,
            min_free_ram_mb=550,
        )


class ZeroTTSLocalProvider:
    """OPTIONAL local Vietnamese CPU TTS provider (MIT, ONNX Runtime, ~1920 MB peak RSS, RTF 0.98x).
    Never loaded simultaneously with KorvaTTS."""

    provider_key = "zerotts_local"

    def synthesize(
        self,
        *,
        text: str,
        out_wav_path: Path,
        voice: str = "baotrang",
        speed: float = 1.0,
        timeout_sec: int = 240,
    ) -> dict[str, Any]:
        return _SIDECAR_MANAGER.synthesize_to_wav(
            provider="zerotts",
            text=text,
            out_wav_path=out_wav_path,
            voice=voice,
            speed=speed,
            timeout_sec=timeout_sec,
            min_free_ram_mb=1500,
        )


class ManualVoiceRecordingProvider:
    """Zero-cost human voice recording or local WAV/MP3 import fallback (always active)."""

    provider_key = "manual_voice_recording"


def list_local_vietnamese_tts_providers() -> list[LocalTTSProviderDescriptor]:
    return [
        LocalTTSProviderDescriptor(
            provider_key="korvatts_local",
            class_name="KorvaTTSLocalProvider",
            display_name="KorvaTTS Local CPU (PRIMARY · Tiếng Việt + Xen tiếng Anh)",
            tier="PRIMARY",
            provider_category="FREE_LOCAL",
            license_name="Apache-2.0",
            is_active=True,
            estimated_peak_ram_mb=676,
            min_free_ram_mb=550,
            sample_rate_hz=44100,
            avg_rtf_measured=0.428,
            voices=KORVATTS_VOICES,
            notes_vi=(
                "Được chọn làm PRIMARY sau benchmark 10 câu: tải 1.59s, chỉ ~676 MB RAM, nhanh gấp 2.3x thời gian thực trên CPU "
                "(RTF 0.428x), 10 giọng Việt 44.1 kHz, 0 clipping. Chỉ dùng cho thuyết minh (không giả giọng hát)."
            ),
        ),
        LocalTTSProviderDescriptor(
            provider_key="zerotts_local",
            class_name="ZeroTTSLocalProvider",
            display_name="ZeroTTS Local CPU (OPTIONAL · 48 kHz)",
            tier="OPTIONAL",
            provider_category="FREE_LOCAL",
            license_name="MIT",
            is_active=True,
            estimated_peak_ram_mb=1921,
            min_free_ram_mb=1500,
            sample_rate_hz=48000,
            avg_rtf_measured=0.977,
            voices=ZEROTTS_VOICES,
            notes_vi=(
                "Engine dự phòng OPTIONAL (MIT, 8 giọng 48 kHz, RTF 0.977x). Dùng ~1.9 GB RAM khi chạy nên luôn chạy trong "
                "sidecar độc lập, tuyệt đối không nạp cùng lúc với KorvaTTS và không clone giọng người thật khi chưa có phép."
            ),
        ),
        LocalTTSProviderDescriptor(
            provider_key="manual_voice_recording",
            class_name="ManualVoiceRecordingProvider",
            display_name="Ghi âm trực tiếp / Nhập bản thu giọng đọc (WAV/MP3)",
            tier="MANUAL_FALLBACK",
            provider_category="FREE_LOCAL",
            license_name="User Owned",
            is_active=True,
            estimated_peak_ram_mb=10,
            min_free_ram_mb=50,
            sample_rate_hz=44100,
            avg_rtf_measured=None,
            voices=[{"id": "human_voice", "label": "Giọng thu trực tiếp của bạn", "gender": "U"}],
            notes_vi="Thu âm bằng micro hoặc nhập WAV/MP3 đã chỉnh sửa từ Audacity (0 USD, hoàn toàn tự nhiên).",
        ),
        LocalTTSProviderDescriptor(
            provider_key="gemini_tts_api_paid",
            class_name="GeminiTTSProvider",
            display_name="Gemini / Cloud TTS API (PAID_DISABLED trong FREE_ONLY)",
            tier="PAID_DISABLED",
            provider_category="PAID_DISABLED",
            license_name="Paid API",
            is_active=False,
            estimated_peak_ram_mb=0,
            min_free_ram_mb=0,
            sample_rate_hz=24000,
            avg_rtf_measured=None,
            voices=[],
            notes_vi="Bị chặn hoàn toàn khi ALLOW_PAID_API_CALLS=false để bảo đảm 0 USD chi phí phát sinh.",
        ),
    ]
