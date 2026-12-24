from __future__ import annotations

import logging
import time
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.core.logging import safe_error_detail
from app.providers.base import (
    ConnectionTestResult,
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
    StructuredGenerationResult,
    TextGenerationProvider,
)
from app.providers.cost_guard import assert_gemini_call_allowed

logger = logging.getLogger("ai_content_studio.providers.gemini")

TModel = TypeVar("TModel", bound=BaseModel)


class GeminiTextProvider(TextGenerationProvider):
    """Real Google Gemini text provider built on the official `google-genai` SDK."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._explicit_api_key = api_key
        self._explicit_default_model = default_model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_text",
            display_name="Google Gemini (Text & Reasoning)",
            capability="TEXT",
            supports_structured_output=True,
            supports_multimodal=True,
            supports_streaming=True,
            notes="Sử dụng SDK chính thức google-genai với Structured Output (Pydantic).",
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
        return get_settings().gemini_text_model

    def is_configured(self) -> bool:
        return bool(self._resolve_api_key())

    def _build_client(self, *, billable: bool = True) -> Any:
        api_key = self._resolve_api_key()
        if not api_key:
            raise ProviderError(
                code="PROVIDER_NOT_CONFIGURED",
                message=(
                    "Chưa cấu hình GEMINI_API_KEY ở backend. "
                    "Hãy sao chép `.env.example` thành `.env`, điền GEMINI_API_KEY rồi khởi động lại backend."
                ),
                retryable=False,
                status_code=400,
            )
        if billable:
            # Fail-closed FREE_ONLY guard: runs before the SDK is imported or any request is sent.
            assert_gemini_call_allowed("Gemini Text API")
        try:
            from google import genai
        except ImportError as exc:
            raise ProviderError(
                code="SDK_NOT_INSTALLED",
                message="Thiếu thư viện chính thức `google-genai` trong môi trường Python backend.",
                detail=safe_error_detail(exc),
                retryable=False,
                status_code=500,
            ) from exc

        return genai.Client(api_key=api_key)

    def _classify_error(self, exc: Exception) -> ProviderError:
        if isinstance(exc, ProviderError):
            return exc
        msg = safe_error_detail(exc)
        lowered = msg.lower()
        if any(k in lowered for k in ("api key", "api_key", "permission_denied", "unauthenticated", "401", "403")):
            return ProviderError(
                code="AUTH_ERROR",
                message="API key Gemini không hợp lệ hoặc không có quyền truy cập mô hình này.",
                detail=msg,
                retryable=False,
                status_code=401,
            )
        if any(k in lowered for k in ("quota", "rate limit", "resource_exhausted", "429")):
            return ProviderError(
                code="QUOTA_EXCEEDED",
                message="Đã vượt hạn mức (quota / rate limit) của Gemini API. Vui lòng thử lại sau hoặc kiểm tra hạn mức tài khoản.",
                detail=msg,
                retryable=True,
                status_code=429,
            )
        if any(k in lowered for k in ("not found", "404", "is not supported")):
            return ProviderError(
                code="MODEL_NOT_AVAILABLE",
                message="Mô hình Gemini đã chọn không khả dụng với tài khoản/khu vực hiện tại. Hãy kiểm tra lại Model ID trong trang Nhà cung cấp AI.",
                detail=msg,
                retryable=False,
                status_code=400,
            )
        if any(k in lowered for k in ("503", "unavailable", "high demand", "overloaded")):
            return ProviderError(
                code="MODEL_OVERLOADED",
                message="Mô hình Gemini đang quá tải tạm thời (503). Hãy thử lại sau vài giây hoặc đổi sang Model ID nhẹ hơn (VD: gemini-3.1-flash-lite).",
                detail=msg,
                retryable=True,
                status_code=503,
            )
        if any(k in lowered for k in ("timeout", "timed out", "deadline")):
            return ProviderError(
                code="TIMEOUT",
                message="Hết thời gian chờ phản hồi từ Gemini API. Bạn có thể thử lại an toàn.",
                detail=msg,
                retryable=True,
                status_code=504,
            )
        if any(k in lowered for k in ("connection", "network", "dns", "ssl", "socket")):
            return ProviderError(
                code="NETWORK_ERROR",
                message="Không thể kết nối tới Gemini API qua Internet. Hãy kiểm tra kết nối mạng.",
                detail=msg,
                retryable=True,
                status_code=503,
            )
        return ProviderError(
            code="PROVIDER_ERROR",
            message="Gemini API trả về lỗi khi xử lý yêu cầu.",
            detail=msg,
            retryable=True,
            status_code=502,
        )

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        temperature: float = 0.7,
    ) -> StructuredGenerationResult[TModel]:
        from google.genai import types

        client = self._build_client()
        target_model = self._resolve_model(model)
        logger.info("Calling Gemini generate_content (model=%s)", target_model)

        try:
            response = client.models.generate_content(
                model=target_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                    temperature=temperature,
                ),
            )
        except Exception as exc:
            logger.warning("Gemini generate_content failed: %s", safe_error_detail(exc))
            raise self._classify_error(exc) from exc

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
                        message="Gemini trả về phản hồi rỗng. Vui lòng thử lại.",
                        retryable=True,
                        status_code=502,
                    )
            except ValidationError as exc:
                raise ProviderError(
                    code="INVALID_RESPONSE",
                    message="Phản hồi từ Gemini không khớp cấu trúc JSON kỳ vọng.",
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

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        if not self.is_configured():
            return ConnectionTestResult(
                ok=False,
                status="PENDING_CREDENTIALS",
                message="Chưa cấu hình GEMINI_API_KEY trong tệp .env ở backend.",
            )

        start = time.perf_counter()
        try:
            # models.list() is a metadata call and is not billed per token.
            client = self._build_client(billable=False)
            available: list[str] = []
            for m in client.models.list():
                name = getattr(m, "name", None)
                actions = getattr(m, "supported_actions", None) or []
                if isinstance(name, str):
                    short_name = name.removeprefix("models/")
                    if "gemini" in short_name.lower() and (
                        not actions or "generateContent" in actions
                    ):
                        available.append(short_name)
                if len(available) >= 25:
                    break
            latency_ms = int((time.perf_counter() - start) * 1000)
            target_model = self._resolve_model(model)
            return ConnectionTestResult(
                ok=True,
                status="CONNECTED",
                latency_ms=latency_ms,
                message=(
                    f"Kết nối Gemini API thành công ({latency_ms}ms). "
                    f"Mô hình đang chọn: {target_model}."
                ),
                available_models=available,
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
