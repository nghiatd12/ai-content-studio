from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.core.logging import safe_error_detail
from app.providers.base import (
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
    StructuredGenerationResult,
    VideoAnalysisProvider,
)
from app.providers.cost_guard import assert_gemini_call_allowed

logger = logging.getLogger("ai_content_studio.providers.gemini_video")

TModel = TypeVar("TModel", bound=BaseModel)


class GeminiVideoAnalysisProvider(VideoAnalysisProvider):
    """Real Google Gemini multimodal video analyzer via official `google-genai` Files API."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._explicit_api_key = api_key
        self._explicit_default_model = default_model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_video_analysis",
            display_name="Google Gemini (Phân tích Video Đa phương thức)",
            capability="TRANSCRIPTION",
            supports_structured_output=True,
            supports_multimodal=True,
            notes="Dùng SDK chính thức google-genai Files API để phân tích video, âm thanh và dòng thời gian.",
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
        return get_settings().gemini_video_model

    def is_configured(self) -> bool:
        return bool(self._resolve_api_key())

    def _build_client(self) -> Any:
        api_key = self._resolve_api_key()
        if not api_key:
            raise ProviderError(
                code="PROVIDER_NOT_CONFIGURED",
                message=(
                    "Chưa cấu hình GEMINI_API_KEY ở backend. "
                    "Hãy điền GEMINI_API_KEY trong tệp .env rồi khởi động lại backend để phân tích video bằng Gemini."
                ),
                retryable=False,
                status_code=400,
            )
        # Fail-closed FREE_ONLY guard: runs before the SDK is imported or any file is uploaded.
        assert_gemini_call_allowed("Gemini Video Analysis API")
        from google import genai

        return genai.Client(api_key=api_key)

    def _classify_error(self, exc: Exception) -> ProviderError:
        if isinstance(exc, ProviderError):
            return exc
        msg = safe_error_detail(exc)
        lowered = msg.lower()
        if any(k in lowered for k in ("api key", "api_key", "permission_denied", "unauthenticated", "401", "403")):
            return ProviderError(
                code="AUTH_ERROR",
                message="API key Gemini không hợp lệ hoặc không có quyền dùng Files API / mô hình này.",
                detail=msg,
                retryable=False,
                status_code=401,
            )
        if any(k in lowered for k in ("quota", "rate limit", "resource_exhausted", "429")):
            return ProviderError(
                code="QUOTA_EXCEEDED",
                message="Đã vượt hạn mức (quota / rate limit) của Gemini API khi phân tích video.",
                detail=msg,
                retryable=True,
                status_code=429,
            )
        if any(k in lowered for k in ("too large", "file size", "payload", "413")):
            return ProviderError(
                code="FILE_TOO_LARGE",
                message="Tệp video vượt quá giới hạn dung lượng của Gemini API. Hãy cắt ngắn hoặc nén tệp trước khi phân tích.",
                detail=msg,
                retryable=False,
                status_code=413,
            )
        if any(k in lowered for k in ("timeout", "timed out", "deadline")):
            return ProviderError(
                code="TIMEOUT",
                message="Hết thời gian chờ Gemini xử lý video. Bạn có thể bấm Thử lại an toàn.",
                detail=msg,
                retryable=True,
                status_code=504,
            )
        return ProviderError(
            code="PROVIDER_ERROR",
            message="Gemini API gặp lỗi khi phân tích video đa phương thức.",
            detail=msg,
            retryable=True,
            status_code=502,
        )

    def analyze_video(
        self,
        *,
        video_path: str | None,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        keyframe_paths: list[str] | None = None,
        is_cancelled: Callable[[], bool] | None = None,
    ) -> StructuredGenerationResult[TModel]:
        from google.genai import types

        client = self._build_client()
        target_model = self._resolve_model(model)
        uploaded_file: Any = None
        contents: list[Any] = []

        try:
            if video_path and Path(video_path).exists():
                logger.info("Uploading reference video to Gemini Files API (model=%s)", target_model)
                uploaded_file = client.files.upload(file=video_path)
                # Poll until ACTIVE
                deadline = time.monotonic() + 300.0
                while True:
                    if is_cancelled and is_cancelled():
                        raise ProviderError(
                            code="JOB_CANCELLED",
                            message="Người dùng đã hủy tác vụ phân tích video.",
                            retryable=False,
                            status_code=499,
                        )
                    state_obj = getattr(uploaded_file, "state", None)
                    state_name = getattr(state_obj, "name", str(state_obj or "")).upper()
                    if state_name == "ACTIVE":
                        break
                    if state_name == "FAILED":
                        raise ProviderError(
                            code="FILE_PROCESSING_FAILED",
                            message="Máy chủ Gemini không thể xử lý định dạng tệp video này.",
                            retryable=False,
                            status_code=422,
                        )
                    if time.monotonic() > deadline:
                        raise ProviderError(
                            code="TIMEOUT",
                            message="Hết thời gian chờ Gemini xử lý tệp video tải lên.",
                            retryable=True,
                            status_code=504,
                        )
                    time.sleep(2.5)
                    uploaded_file = client.files.get(name=uploaded_file.name)
                contents.append(uploaded_file)
            elif keyframe_paths:
                from PIL import Image

                for kf in keyframe_paths[:10]:
                    p = Path(kf)
                    if p.exists():
                        with Image.open(p) as im:
                            contents.append(im.copy())

            contents.append(prompt)

            if is_cancelled and is_cancelled():
                raise ProviderError(
                    code="JOB_CANCELLED",
                    message="Người dùng đã hủy tác vụ phân tích video.",
                    retryable=False,
                    status_code=499,
                )

            response = client.models.generate_content(
                model=target_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                    temperature=0.3,
                ),
            )
        except Exception as exc:
            logger.warning("Gemini video analysis failed: %s", safe_error_detail(exc))
            raise self._classify_error(exc) from exc
        finally:
            if uploaded_file is not None and getattr(uploaded_file, "name", None):
                try:
                    client.files.delete(name=uploaded_file.name)
                except Exception:
                    logger.debug("Ignoring remote file cleanup error.")

        raw_text = getattr(response, "text", None) or ""
        parsed = getattr(response, "parsed", None)

        if isinstance(parsed, response_schema):
            validated = parsed
        else:
            try:
                if parsed is not None:
                    validated = response_schema.model_validate(parsed)
                elif raw_text.strip():
                    validated = response_schema.model_validate_json(raw_text)
                else:
                    raise ProviderError(
                        code="EMPTY_RESPONSE",
                        message="Gemini trả về phản hồi rỗng khi phân tích video.",
                        retryable=True,
                        status_code=502,
                    )
            except ValidationError as exc:
                raise ProviderError(
                    code="INVALID_RESPONSE",
                    message="Báo cáo phân tích video từ Gemini không khớp cấu trúc JSON kỳ vọng.",
                    detail=safe_error_detail(exc),
                    retryable=True,
                    status_code=502,
                ) from exc

        usage_meta = getattr(response, "usage_metadata", None)
        usage = ProviderUsage(
            input_tokens=getattr(usage_meta, "prompt_token_count", None) if usage_meta else None,
            output_tokens=getattr(usage_meta, "candidates_token_count", None) if usage_meta else None,
            total_tokens=getattr(usage_meta, "total_token_count", None) if usage_meta else None,
            raw={
                "prompt_token_count": getattr(usage_meta, "prompt_token_count", None),
                "candidates_token_count": getattr(usage_meta, "candidates_token_count", None),
                "total_token_count": getattr(usage_meta, "total_token_count", None),
            }
            if usage_meta
            else {},
        )

        return StructuredGenerationResult(
            data=validated,
            model=target_model,
            provider=self.capabilities.provider_key,
            usage=usage,
            raw_text=raw_text,
        )
