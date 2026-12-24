from __future__ import annotations

import io
import logging
import time
from pathlib import Path
from typing import Any

from PIL import Image

from app.core.config import get_settings
from app.core.logging import safe_error_detail
from app.providers.base import (
    ConnectionTestResult,
    GeneratedImageItem,
    ImageGenerationProvider,
    ImageGenerationResult,
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
)

logger = logging.getLogger("ai_content_studio.providers.gemini_image")

ALLOWED_ASPECT_RATIOS = {"1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9", "4:5", "5:4"}


class GeminiImageProvider(ImageGenerationProvider):
    """Real Google Gemini Image provider built on the official `google-genai` SDK.

    Uses `client.models.generate_content` with `response_modalities=["IMAGE"]`
    and `types.ImageConfig(aspect_ratio=...)` per current Google AI Gemini API docs.
    """

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._explicit_api_key = api_key
        self._explicit_default_model = default_model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_image",
            display_name="Google Gemini Image (Studio hình ảnh)",
            capability="IMAGE",
            supports_structured_output=False,
            supports_multimodal=True,
            supports_streaming=False,
            notes="Sử dụng SDK chính thức google-genai (generate_content với response_modalities=['IMAGE']) và hỗ trợ ảnh tham chiếu.",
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
        return get_settings().gemini_image_model

    def is_configured(self) -> bool:
        return bool(self._resolve_api_key())

    def _build_client(self) -> Any:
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
        if get_settings().is_free_only_audio:
            raise ProviderError(
                code="PAID_API_BLOCKED_FREE_ONLY",
                message=(
                    "Đã chặn Gemini Image API vì hệ thống đang ở chế độ FREE_ONLY (ALLOW_PAID_API_CALLS=false). "
                    "Hãy dùng LocalAssetProvider (0 USD) hoặc nhập ảnh thủ công từ Google Flow / Google AI Studio."
                ),
                retryable=False,
                status_code=403,
            )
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

        return genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})

    def _classify_error(self, exc: Exception) -> ProviderError:
        if isinstance(exc, ProviderError):
            return exc
        msg = safe_error_detail(exc)
        lowered = msg.lower()
        if any(k in lowered for k in ("api key", "api_key", "permission_denied", "unauthenticated", "401", "403")):
            return ProviderError(
                code="AUTH_ERROR",
                message="API key Gemini không hợp lệ hoặc không có quyền truy cập mô hình tạo ảnh này.",
                detail=msg,
                retryable=False,
                status_code=401,
            )
        if any(k in lowered for k in ("quota", "rate limit", "resource_exhausted", "429")):
            return ProviderError(
                code="QUOTA_EXCEEDED",
                message="Đã vượt hạn mức (quota / rate limit) của Gemini Image API. Vui lòng thử lại sau hoặc kiểm tra hạn mức tài khoản.",
                detail=msg,
                retryable=True,
                status_code=429,
            )
        if any(k in lowered for k in ("not found", "404", "is not supported", "does not support")):
            return ProviderError(
                code="MODEL_NOT_AVAILABLE",
                message=(
                    "Mô hình tạo ảnh Gemini đã chọn không khả dụng hoặc không hỗ trợ xuất ảnh trên tài khoản hiện tại. "
                    "Hãy kiểm tra lại Model ID trong trang Nhà cung cấp AI."
                ),
                detail=msg,
                retryable=False,
                status_code=400,
            )
        if any(k in lowered for k in ("safety", "blocked", "prohibited", "policy")):
            return ProviderError(
                code="CONTENT_POLICY",
                message="Yêu cầu tạo ảnh bị bộ lọc an toàn của nhà cung cấp từ chối. Hãy điều chỉnh lại mô tả prompt.",
                detail=msg,
                retryable=False,
                status_code=400,
            )
        if any(k in lowered for k in ("timeout", "timed out", "deadline")):
            return ProviderError(
                code="TIMEOUT",
                message="Hết thời gian chờ phản hồi từ Gemini Image API. Bạn có thể thử lại an toàn.",
                detail=msg,
                retryable=True,
                status_code=504,
            )
        if any(k in lowered for k in ("connection", "network", "dns", "ssl", "socket")):
            return ProviderError(
                code="NETWORK_ERROR",
                message="Không thể kết nối tới Gemini Image API qua Internet. Hãy kiểm tra kết nối mạng.",
                detail=msg,
                retryable=True,
                status_code=503,
            )
        return ProviderError(
            code="PROVIDER_ERROR",
            message="Gemini Image API trả về lỗi khi tạo ảnh.",
            detail=msg,
            retryable=True,
            status_code=502,
        )

    def _load_reference_images(self, paths: list[str] | None) -> list[Image.Image]:
        loaded: list[Image.Image] = []
        if not paths:
            return loaded
        for raw_path in paths[:6]:
            p = Path(raw_path)
            if not p.exists() or not p.is_file():
                continue
            try:
                with Image.open(p) as img:
                    loaded.append(img.convert("RGB"))
            except Exception as exc:
                logger.warning("Skipping unreadable reference image %s: %s", p.name, safe_error_detail(exc))
        return loaded

    def _extract_images_from_response(self, response: Any) -> list[GeneratedImageItem]:
        items: list[GeneratedImageItem] = []
        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) or []
            for part in parts:
                inline = getattr(part, "inline_data", None)
                if not inline:
                    continue
                raw_data = getattr(inline, "data", None)
                if not raw_data:
                    continue
                if isinstance(raw_data, str):
                    import base64

                    raw_bytes = base64.b64decode(raw_data)
                else:
                    raw_bytes = bytes(raw_data)
                mime_type = getattr(inline, "mime_type", None) or "image/png"
                width: int | None = None
                height: int | None = None
                try:
                    with Image.open(io.BytesIO(raw_bytes)) as pil_img:
                        width, height = pil_img.size
                except Exception:
                    pass
                items.append(
                    GeneratedImageItem(
                        image_bytes=raw_bytes,
                        mime_type=mime_type,
                        width=width,
                        height=height,
                    )
                )
        return items

    def generate_images(
        self,
        *,
        prompt: str,
        aspect_ratio: str = "16:9",
        num_candidates: int = 2,
        reference_image_paths: list[str] | None = None,
        style_hint: str | None = None,
        model: str | None = None,
    ) -> ImageGenerationResult:
        from google.genai import types

        client = self._build_client()
        target_model = self._resolve_model(model)
        safe_count = max(1, min(int(num_candidates), 4))
        safe_ratio = aspect_ratio if aspect_ratio in ALLOWED_ASPECT_RATIOS else "16:9"

        ref_images = self._load_reference_images(reference_image_paths)
        base_prompt = prompt.strip()
        if style_hint and style_hint.strip():
            base_prompt = f"{base_prompt}\n\nVisual style direction: {style_hint.strip()}"
        if ref_images:
            base_prompt = (
                f"{base_prompt}\n\n"
                "Maintain strong visual consistency with the provided reference image(s) "
                "(character appearance, lighting palette, and environment design)."
            )

        collected: list[GeneratedImageItem] = []
        total_in = 0
        total_out = 0
        total_tok = 0
        any_usage = False

        for idx in range(safe_count):
            if len(collected) >= safe_count:
                break
            variant_prompt = base_prompt
            if safe_count > 1:
                variant_prompt = (
                    f"{base_prompt}\n\n"
                    f"(Candidate framing variation #{idx + 1} of {safe_count}: keep the core subject, "
                    "character and environment consistent while offering a distinct, clean cinematic composition.)"
                )
            contents: list[Any] = [variant_prompt, *ref_images]
            logger.info(
                "Calling Gemini image generate_content (model=%s, candidate=%d/%d, ratio=%s, refs=%d)",
                target_model,
                idx + 1,
                safe_count,
                safe_ratio,
                len(ref_images),
            )
            try:
                response = client.models.generate_content(
                    model=target_model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_modalities=["IMAGE"],
                        image_config=types.ImageConfig(aspect_ratio=safe_ratio),
                    ),
                )
            except Exception as exc:
                logger.warning("Gemini image generation failed: %s", safe_error_detail(exc))
                if collected:
                    # Partial success: keep already-generated images rather than losing user spend
                    break
                raise self._classify_error(exc) from exc

            usage_meta = getattr(response, "usage_metadata", None)
            if usage_meta:
                any_usage = True
                total_in += int(getattr(usage_meta, "prompt_token_count", 0) or 0)
                total_out += int(getattr(usage_meta, "candidates_token_count", 0) or 0)
                total_tok += int(getattr(usage_meta, "total_token_count", 0) or 0)

            extracted = self._extract_images_from_response(response)
            for item in extracted:
                if len(collected) < safe_count:
                    collected.append(item)

        if not collected:
            raise ProviderError(
                code="EMPTY_IMAGE_RESPONSE",
                message=(
                    "Mô hình Gemini không trả về dữ liệu hình ảnh nào cho yêu cầu này. "
                    "Hãy kiểm tra Model ID hỗ trợ tạo ảnh (ví dụ gemini-2.5-flash-image) hoặc điều chỉnh prompt."
                ),
                retryable=True,
                status_code=502,
            )

        usage = ProviderUsage(
            input_tokens=total_in if any_usage else None,
            output_tokens=total_out if any_usage else None,
            total_tokens=total_tok if any_usage else None,
            raw={
                "images_generated": len(collected),
                "aspect_ratio": safe_ratio,
                "reference_images_count": len(ref_images),
            },
        )
        return ImageGenerationResult(
            images=collected,
            model=target_model,
            provider=self.capabilities.provider_key,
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
            image_models: list[str] = []
            for m in client.models.list():
                name = getattr(m, "name", None)
                if isinstance(name, str):
                    short_name = name.removeprefix("models/")
                    low = short_name.lower()
                    if "image" in low or "nano-banana" in low:
                        image_models.append(short_name)
                if len(image_models) >= 20:
                    break
            latency_ms = int((time.perf_counter() - start) * 1000)
            target_model = self._resolve_model(model)
            return ConnectionTestResult(
                ok=True,
                status="CONNECTED",
                latency_ms=latency_ms,
                message=(
                    f"Kết nối Gemini Image API thành công ({latency_ms}ms). "
                    f"Mô hình tạo ảnh đang chọn: {target_model}."
                ),
                available_models=image_models,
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
