from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings


@dataclass(slots=True)
class FreeNarrationProviderSpec:
    provider_key: str
    display_name: str
    cost_classification: str  # FREE_LOCAL | FREE_WEB_MANUAL
    is_active_in_current_mode: bool
    disabled_reason: str | None
    is_free: bool
    requires_subscription: bool
    requires_prepaid_credits: bool
    requires_api_billing: bool
    commercial_usage_allowed: bool
    download_allowed: bool
    api_available: bool
    supports_vietnamese: bool
    notes: str


def detect_local_vietnamese_tts() -> tuple[bool, str]:
    """Honestly probe local Windows SAPI5 vi-VN voice or local Piper vi_VN ONNX model."""
    settings = get_settings()
    if settings.local_piper_model_path:
        p = Path(settings.local_piper_model_path)
        if p.exists() and p.is_file():
            return True, f"Đã phát hiện model Piper cục bộ: {p.name}"

    if shutil.which("powershell"):
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Add-Type -AssemblyName System.Speech; "
                    "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                    "$s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Culture.Name + '|' + $_.VoiceInfo.Name }",
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                vi_voices = [
                    line.strip()
                    for line in proc.stdout.splitlines()
                    if line.strip().lower().startswith("vi-")
                ]
                if vi_voices:
                    return True, f"Đã phát hiện giọng Windows SAPI5 tiếng Việt: {', '.join(vi_voices)}"
        except Exception:
            pass

    return (
        False,
        "Máy Windows hiện chưa cài giọng tiếng Việt cục bộ (SAPI5 hiện chỉ có giọng en-US và chưa cấu hình LOCAL_PIPER_MODEL_PATH). "
        "Khuyến nghị dùng Ghi âm giọng trực tiếp hoặc Nhập file giọng đọc từ công cụ TTS miễn phí bên ngoài.",
    )


def list_free_narration_provider_specs() -> list[FreeNarrationProviderSpec]:
    has_local_vi, local_vi_note = detect_local_vietnamese_tts()
    return [
        FreeNarrationProviderSpec(
            provider_key="korvatts_local",
            display_name="KorvaTTSLocalProvider (PRIMARY · Giọng Việt ONNX CPU · Apache-2.0)",
            cost_classification="FREE_LOCAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=True,
            supports_vietnamese=True,
            notes="Chạy cục bộ trong tiến trình sidecar độc lập (10 giọng Việt 44.1 kHz, ~676 MB RAM, RTF 0.43x). Chỉ dùng cho thuyết minh, không giả giọng hát.",
        ),
        FreeNarrationProviderSpec(
            provider_key="zerotts_local",
            display_name="ZeroTTSLocalProvider (OPTIONAL · Giọng Việt ONNX CPU · MIT)",
            cost_classification="FREE_LOCAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=True,
            supports_vietnamese=True,
            notes="Engine dự phòng cục bộ (8 giọng Việt 48 kHz, ~1.9 GB RAM). Chỉ nạp đơn lẻ khi đủ RAM trống, không nạp đồng thời với KorvaTTS.",
        ),
        FreeNarrationProviderSpec(
            provider_key="manual_voice_recording",
            display_name="ManualVoiceRecordingProvider (Tự thu âm giọng đọc / Nhập bản thu)",
            cost_classification="FREE_LOCAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=False,
            supports_vietnamese=True,
            notes="Ghi âm trực tiếp bằng micro trên trình duyệt hoặc tải tệp thu âm WAV/MP3 cục bộ. Giọng tiếng Việt tự nhiên 100%, miễn phí hoàn toàn.",
        ),
        FreeNarrationProviderSpec(
            provider_key="external_tts_manual_import",
            display_name="ExternalTTSManualImportProvider (Nhập giọng đọc từ công cụ TTS miễn phí)",
            cost_classification="FREE_WEB_MANUAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=False,
            download_allowed=True,
            api_available=False,
            supports_vietnamese=True,
            notes="Sao chép lời thuyết minh tiếng Việt sang công cụ TTS miễn phí bên ngoài rồi tải tệp WAV/MP3 vào dự án để ghép & ducking nhạc nền.",
        ),
        FreeNarrationProviderSpec(
            provider_key="local_tts_provider",
            display_name="LocalTTSProvider (TTS chạy cục bộ trên Windows — SAPI5 / Piper)",
            cost_classification="FREE_LOCAL",
            is_active_in_current_mode=has_local_vi,
            disabled_reason=None if has_local_vi else local_vi_note,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=False,
            supports_vietnamese=has_local_vi,
            notes=local_vi_note,
        ),
    ]
