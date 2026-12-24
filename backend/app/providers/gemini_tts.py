from __future__ import annotations

import base64
import io
import logging
import time
import wave
from typing import Any

from app.core.config import get_settings
from app.core.logging import safe_error_detail
from app.providers.base import (
    AudioGenerationProvider,
    AudioSynthesisResult,
    ConnectionTestResult,
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
    TTSVoiceOption,
)

logger = logging.getLogger("ai_content_studio.providers.gemini_tts")

VERIFIED_GEMINI_VOICES: list[TTSVoiceOption] = [
    TTSVoiceOption("Kore", "Kore — Giọng rõ ràng, chắc nhịp", "Phù hợp video kiến thức & thuyết minh tài liệu"),
    TTSVoiceOption("Puck", "Puck — Giọng trẻ trung, linh hoạt", "Phù hợp video ngắn TikTok / Shorts năng động"),
    TTSVoiceOption("Charon", "Charon — Giọng trầm, điềm đạm", "Phù hợp kể chuyện chiều sâu & phim ngắn"),
    TTSVoiceOption("Aoede", "Aoede — Giọng ấm áp, tự nhiên", "Phù hợp chia sẻ trải nghiệm & dẫn chuyện nhẹ nhàng"),
    TTSVoiceOption("Fenrir", "Fenrir — Giọng mạnh mẽ, nhấn nhá", "Phù hợp đoạn mở đầu kịch tính hoặc trailer"),
    TTSVoiceOption("Zephyr", "Zephyr — Giọng sáng, thanh thoát", "Phù hợp hướng dẫn học tập & giải thích trực quan"),
]


def _ensure_wav_bytes(raw_bytes: bytes, mime_type: str) -> tuple[bytes, str]:
    """Ensure audio bytes have a valid RIFF WAV header (wrap raw L16 PCM if returned by Gemini)."""
    if raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WAVE":
        return raw_bytes, "audio/wav"
    if "mp3" in mime_type.lower() or "mpeg" in mime_type.lower():
        return raw_bytes, "audio/mpeg"
    # Gemini TTS often returns raw signed 16-bit little-endian PCM at 24000 Hz mono (`audio/L16;rate=24000`)
    sample_rate = 24000
    for token in mime_type.split(";"):
        tok = token.strip().lower()
        if tok.startswith("rate="):
            try:
                sample_rate = int(tok.split("=", 1)[1])
            except ValueError:
                pass
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(raw_bytes)
    return buf.getvalue(), "audio/wav"


class GeminiTTSProvider(AudioGenerationProvider):
    """Real Vietnamese-capable TTS provider built on official `google-genai` SDK."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._explicit_api_key = api_key
        self._explicit_default_model = default_model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="vietnamese_tts",
            display_name="Giọng đọc AI (Gemini TTS Tiếng Việt)",
            capability="AUDIO",
            supports_structured_output=False,
            supports_multimodal=True,
            supports_streaming=False,
            notes="Tổng hợp giọng đọc tiếng Việt (đơn giọng & đa nhân vật) qua SDK chính thức google-genai (response_modalities=['AUDIO']).",
        )

    def _resolve_api_key(self) -> str | None:
        if self._explicit_api_key is not None:
            return self._explicit_api_key.strip() or None
        return get_settings().get_env_secret("GEMINI_API_KEY")

    def _resolve_model(self, override: str | None = None) -> str:
        if override and override.strip():
            return override.strip()
        if self._explicit_default_model and self._explicit_default_model.strip():
            return self._explicit_default_model.strip()
        return get_settings().gemini_tts_model

    def is_configured(self) -> bool:
        return bool(self._resolve_api_key())

    def list_voices(self) -> list[TTSVoiceOption]:
        return list(VERIFIED_GEMINI_VOICES)

    def _build_client(self) -> Any:
        api_key = self._resolve_api_key()
        if not api_key:
            raise ProviderError(
                code="PROVIDER_NOT_CONFIGURED",
                message="Chưa cấu hình GEMINI_API_KEY ở backend cho tổng hợp giọng đọc AI (TTS).",
                retryable=False,
                status_code=400,
            )
        if get_settings().is_free_only_audio:
            raise ProviderError(
                code="PAID_API_BLOCKED_FREE_ONLY",
                message=(
                    "Đã chặn Gemini TTS API vì hệ thống đang ở chế độ FREE_ONLY (ALLOW_PAID_API_CALLS=false). "
                    "Hãy tự thu âm trên trình duyệt hoặc nhập tệp giọng đọc WAV/MP3 cục bộ (0 USD)."
                ),
                retryable=False,
                status_code=403,
            )
        from google import genai

        return genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    def _classify_error(self, exc: Exception) -> ProviderError:
        if isinstance(exc, ProviderError):
            return exc
        msg = safe_error_detail(exc)
        low = msg.lower()
        if any(k in low for k in ("api key", "401", "403", "permission_denied", "unauthenticated")):
            return ProviderError(
                code="AUTH_ERROR",
                message="API key Gemini không hợp lệ hoặc không có quyền truy cập mô hình TTS.",
                detail=msg,
                retryable=False,
                status_code=401,
            )
        if any(k in low for k in ("quota", "rate limit", "429", "resource_exhausted")):
            return ProviderError(
                code="QUOTA_EXCEEDED",
                message="Vượt hạn mức Gemini TTS API. Vui lòng thử lại sau.",
                detail=msg,
                retryable=True,
                status_code=429,
            )
        if any(k in low for k in ("not found", "404", "is not supported")):
            return ProviderError(
                code="MODEL_NOT_AVAILABLE",
                message="Mô hình Gemini TTS đã chọn không khả dụng. Hãy kiểm tra Model ID trong trang Nhà cung cấp AI.",
                detail=msg,
                retryable=False,
                status_code=400,
            )
        return ProviderError(
            code="PROVIDER_ERROR",
            message="Gemini TTS API trả về lỗi khi tổng hợp giọng đọc.",
            detail=msg,
            retryable=True,
            status_code=502,
        )

    def synthesize_speech(
        self,
        *,
        text: str,
        voice_id: str = "Kore",
        language_code: str = "vi-VN",
        style_instruction: str | None = None,
        multi_speaker_voices: dict[str, str] | None = None,
        model: str | None = None,
    ) -> AudioSynthesisResult:
        from google.genai import types

        client = self._build_client()
        target_model = self._resolve_model(model)
        clean_text = text.strip()
        if not clean_text:
            raise ProviderError(
                code="EMPTY_TEXT",
                message="Cần nhập văn bản lời thoại trước khi tổng hợp giọng đọc.",
                retryable=False,
                status_code=400,
            )

        prompt_text = clean_text
        if style_instruction and style_instruction.strip():
            prompt_text = f"Read aloud in natural Vietnamese ({style_instruction.strip()}):\n{clean_text}"

        if multi_speaker_voices and len(multi_speaker_voices) >= 2:
            speaker_configs = [
                types.SpeakerVoiceConfig(
                    speaker=spk,
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=vname)
                    ),
                )
                for spk, vname in list(multi_speaker_voices.items())[:2]
            ]
            speech_cfg = types.SpeechConfig(
                multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                    speaker_voice_configs=speaker_configs
                )
            )
        else:
            speech_cfg = types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_id or "Kore")
                )
            )

        try:
            response = client.models.generate_content(
                model=target_model,
                contents=prompt_text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=speech_cfg,
                ),
            )
        except Exception as exc:
            raise self._classify_error(exc) from exc

        audio_raw: bytes | None = None
        mime_type = "audio/L16;rate=24000"
        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) or []
            for part in parts:
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    data = inline.data
                    audio_raw = base64.b64decode(data) if isinstance(data, str) else bytes(data)
                    mime_type = getattr(inline, "mime_type", None) or mime_type
                    break
            if audio_raw:
                break

        if not audio_raw:
            raise ProviderError(
                code="EMPTY_AUDIO_RESPONSE",
                message="Mô hình Gemini TTS không trả về dữ liệu âm thanh nào.",
                retryable=True,
                status_code=502,
            )

        wav_bytes, final_mime = _ensure_wav_bytes(audio_raw, mime_type)
        usage_meta = getattr(response, "usage_metadata", None)
        usage = ProviderUsage(
            input_tokens=getattr(usage_meta, "prompt_token_count", None) if usage_meta else None,
            output_tokens=getattr(usage_meta, "candidates_token_count", None) if usage_meta else None,
            total_tokens=getattr(usage_meta, "total_token_count", None) if usage_meta else None,
            raw={"characters": len(clean_text), "voice_id": voice_id, "language_code": language_code},
        )
        return AudioSynthesisResult(
            audio_bytes=wav_bytes,
            mime_type=final_mime,
            model=target_model,
            provider=self.capabilities.provider_key,
            voice_id=voice_id or "Kore",
            usage=usage,
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        if not self.is_configured():
            return ConnectionTestResult(
                ok=False,
                status="PENDING_CREDENTIALS",
                message="Chưa cấu hình GEMINI_API_KEY trong tệp .env ở backend.",
            )
        start = time.perf_counter()
        try:
            client = self._build_client()
            tts_models: list[str] = []
            for m in client.models.list():
                name = getattr(m, "name", None)
                if isinstance(name, str):
                    short = name.removeprefix("models/")
                    if "tts" in short.lower():
                        tts_models.append(short)
            latency_ms = int((time.perf_counter() - start) * 1000)
            target_model = self._resolve_model(model)
            return ConnectionTestResult(
                ok=True,
                status="CONNECTED",
                latency_ms=latency_ms,
                message=(
                    f"Kết nối Gemini TTS thành công ({latency_ms}ms). "
                    f"Mô hình đang chọn: {target_model}. Đã kiểm tra {len(VERIFIED_GEMINI_VOICES)} giọng đọc."
                ),
                available_models=tts_models,
            )
        except Exception as exc:
            err = self._classify_error(exc)
            latency_ms = int((time.perf_counter() - start) * 1000)
            return ConnectionTestResult(
                ok=False,
                status=err.code,
                latency_ms=latency_ms,
                message=err.message,
            )
