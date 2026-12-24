from __future__ import annotations

import logging
import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.logging import safe_error_detail
from app.providers.base import (
    ConnectionTestResult,
    GeneratedVideoClip,
    ProviderCapabilities,
    ProviderError,
    ProviderUsage,
    VideoCapabilitySpec,
    VideoGenerationProvider,
    VideoGenerationResult,
)

logger = logging.getLogger("ai_content_studio.providers.google_veo")


class GoogleVeoVideoProvider(VideoGenerationProvider):
    """Real Google Veo video generation adapter built on official `google-genai` SDK."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._explicit_api_key = api_key
        self._explicit_default_model = default_model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="google_veo",
            display_name="Google Video API (Veo)",
            capability="VIDEO",
            supports_structured_output=False,
            supports_multimodal=True,
            supports_streaming=False,
            notes="Sử dụng SDK chính thức google-genai (client.models.generate_videos + long-running operation polling).",
        )

    def capability_spec(self) -> VideoCapabilitySpec:
        return VideoCapabilitySpec(
            provider_key="google_veo",
            display_name="Google Video API (Veo)",
            supported_aspect_ratios=["16:9", "9:16"],
            supported_durations_sec=[4, 6, 8],
            supported_resolutions=["720p", "1080p"],
            supports_image_to_video=True,
            supports_negative_prompt=True,
            supports_camera_control=False,
            supports_character_lock=False,
            max_takes_per_request=2,
            notes="Chỉ hiển thị thông số được Veo API hỗ trợ thực tế. Độ phân giải tối đa phụ thuộc gói tài khoản & Model ID.",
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
        return get_settings().gemini_veo_model

    def is_configured(self) -> bool:
        return bool(self._resolve_api_key())

    def _build_client(self) -> Any:
        api_key = self._resolve_api_key()
        if not api_key:
            raise ProviderError(
                code="PROVIDER_NOT_CONFIGURED",
                message="Chưa cấu hình GEMINI_API_KEY ở backend cho Google Veo Video API.",
                retryable=False,
                status_code=400,
            )
        if get_settings().is_free_only_audio:
            raise ProviderError(
                code="PAID_API_BLOCKED_FREE_ONLY",
                message=(
                    "Đã chặn Google Veo Video API vì hệ thống đang ở chế độ FREE_ONLY (ALLOW_PAID_API_CALLS=false). "
                    "Hãy dùng Google Flow Bridge (Google AI Pro · 0 USD phí API) hoặc Remotion Studio cục bộ."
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
                message="Tài khoản Gemini API chưa được cấp quyền truy cập Veo hoặc API key không hợp lệ.",
                detail=msg,
                retryable=False,
                status_code=403,
            )
        if any(k in low for k in ("quota", "rate limit", "429", "resource_exhausted", "billing")):
            return ProviderError(
                code="QUOTA_EXCEEDED",
                message="Vượt hạn mức (quota / billing) cho Google Veo API. Vui lòng kiểm tra thanh toán trên Google AI Studio.",
                detail=msg,
                retryable=False,
                status_code=429,
            )
        if any(k in low for k in ("only supported in", "enterprise", "vertex")):
            return ProviderError(
                code="PROVIDER_TIER_UNSUPPORTED",
                message=(
                    "Khóa Gemini Developer API hiện tại không hỗ trợ gọi trực tiếp Veo Video API (chỉ khả dụng ở gói Vertex AI / Enterprise). "
                    "Hãy sử dụng quy trình Google Flow Manual Handoff (Xuất ZIP & Nhập MP4) ngay bên trái."
                ),
                detail=msg,
                retryable=False,
                status_code=400,
            )
        if any(k in low for k in ("not found", "404", "is not supported")):
            return ProviderError(
                code="MODEL_NOT_AVAILABLE",
                message="Mô hình Veo đã chọn không khả dụng trên tài khoản hiện tại. Hãy kiểm tra Model ID trong trang Nhà cung cấp AI.",
                detail=msg,
                retryable=False,
                status_code=400,
            )
        return ProviderError(
            code="PROVIDER_ERROR",
            message="Google Veo API trả về lỗi khi tạo video.",
            detail=msg,
            retryable=False,
            status_code=502,
        )

    def generate_videos(
        self,
        *,
        prompt: str,
        output_dir: str,
        aspect_ratio: str = "16:9",
        duration_seconds: int = 6,
        resolution: str = "720p",
        num_takes: int = 1,
        reference_image_path: str | None = None,
        negative_prompt: str | None = None,
        model: str | None = None,
        on_task_started: Any | None = None,
    ) -> VideoGenerationResult:
        from google.genai import types

        client = self._build_client()
        target_model = self._resolve_model(model)
        safe_takes = max(1, min(int(num_takes), 2))
        safe_ratio = aspect_ratio if aspect_ratio in ("16:9", "9:16") else "16:9"
        safe_dur = duration_seconds if duration_seconds in (4, 6, 8) else 6
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        image_arg = None
        if reference_image_path and Path(reference_image_path).is_file():
            try:
                image_arg = types.Image.from_file(location=reference_image_path)
            except Exception as exc:
                logger.warning("Skipping invalid reference image for Veo: %s", safe_error_detail(exc))

        config_kwargs: dict[str, Any] = {
            "aspect_ratio": safe_ratio,
            "number_of_videos": safe_takes,
            "duration_seconds": safe_dur,
        }
        if resolution in ("720p", "1080p"):
            config_kwargs["resolution"] = resolution
        if negative_prompt and negative_prompt.strip():
            config_kwargs["negative_prompt"] = negative_prompt.strip()

        try:
            call_kwargs: dict[str, Any] = {
                "model": target_model,
                "prompt": prompt.strip(),
                "config": types.GenerateVideosConfig(**config_kwargs),
            }
            if image_arg is not None:
                call_kwargs["image"] = image_arg

            operation = client.models.generate_videos(**call_kwargs)
            task_id = getattr(operation, "name", None)
            if on_task_started and task_id:
                on_task_started(str(task_id))

            deadline = time.monotonic() + 480.0
            while not getattr(operation, "done", False):
                if time.monotonic() > deadline:
                    raise ProviderError(
                        code="TIMEOUT",
                        message="Hết thời gian chờ Google Veo hoàn tất tạo video. Không tự động thử lại để tránh phát sinh chi phí kép.",
                        retryable=False,
                        status_code=504,
                    )
                time.sleep(8)
                operation = client.operations.get(operation)

            op_error = getattr(operation, "error", None)
            if op_error:
                raise ProviderError(
                    code="PROVIDER_ERROR",
                    message=f"Google Veo báo lỗi tác vụ: {op_error}",
                    retryable=False,
                    status_code=502,
                )

            response = getattr(operation, "response", None)
            generated_videos = getattr(response, "generated_videos", None) or []
            if not generated_videos:
                raise ProviderError(
                    code="EMPTY_VIDEO_RESPONSE",
                    message="Google Veo hoàn tất nhưng không trả về tệp video nào.",
                    retryable=False,
                    status_code=502,
                )

            clips: list[GeneratedVideoClip] = []
            for idx, gv in enumerate(generated_videos, start=1):
                dest = out_path / f"veo_{uuid.uuid4().hex[:10]}_take{idx}.mp4"
                video_file = getattr(gv, "video", None)
                if video_file is None:
                    continue
                client.files.download(file=video_file, destination=str(dest))
                clips.append(
                    GeneratedVideoClip(
                        file_path=str(dest),
                        mime_type="video/mp4",
                        provider_task_id=str(task_id) if task_id else None,
                    )
                )

            if not clips:
                raise ProviderError(
                    code="EMPTY_VIDEO_RESPONSE",
                    message="Không thể tải tệp MP4 từ kết quả Google Veo.",
                    retryable=False,
                    status_code=502,
                )

            return VideoGenerationResult(
                clips=clips,
                model=target_model,
                provider=self.capabilities.provider_key,
                provider_task_id=str(task_id) if task_id else None,
                usage=ProviderUsage(
                    raw={
                        "videos_generated": len(clips),
                        "duration_seconds": safe_dur,
                        "aspect_ratio": safe_ratio,
                        "resolution": resolution,
                    }
                ),
            )
        except Exception as exc:
            raise self._classify_error(exc) from exc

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
            veo_models: list[str] = []
            for m in client.models.list():
                name = getattr(m, "name", None)
                if isinstance(name, str):
                    short = name.removeprefix("models/")
                    if "veo" in short.lower():
                        veo_models.append(short)
            latency_ms = int((time.perf_counter() - start) * 1000)
            target_model = self._resolve_model(model)
            return ConnectionTestResult(
                ok=True,
                status="CONNECTED",
                latency_ms=latency_ms,
                message=(
                    f"Kết nối API danh sách mô hình Veo thành công ({latency_ms}ms). "
                    f"Mô hình đang chọn: {target_model}. Tìm thấy {len(veo_models)} mô hình Veo trên tài khoản."
                ),
                available_models=veo_models,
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


class KlingVideoProvider(VideoGenerationProvider):
    """Kling Video API adapter — strictly inactive until user supplies valid credentials."""

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="kling_video",
            display_name="Kling Video API",
            capability="VIDEO",
            supports_structured_output=False,
            supports_multimodal=True,
            notes="Chỉ kích hoạt khi người dùng cung cấp KLING_ACCESS_KEY & KLING_SECRET_KEY hợp lệ trong .env.",
        )

    def capability_spec(self) -> VideoCapabilitySpec:
        return VideoCapabilitySpec(
            provider_key="kling_video",
            display_name="Kling Video API",
            supported_aspect_ratios=["16:9", "9:16", "1:1"],
            supported_durations_sec=[5, 10],
            supported_resolutions=["720p", "1080p"],
            supports_image_to_video=True,
            supports_negative_prompt=True,
            supports_camera_control=False,
            supports_character_lock=False,
            max_takes_per_request=2,
            notes="Đang chờ khóa xác thực Kling API (KLING_ACCESS_KEY / KLING_SECRET_KEY).",
        )

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.get_env_secret("KLING_ACCESS_KEY") and settings.get_env_secret("KLING_SECRET_KEY"))

    def generate_videos(self, **kwargs: Any) -> VideoGenerationResult:
        if not self.is_configured():
            raise ProviderError(
                code="PENDING_CREDENTIALS",
                message="Chưa cấu hình KLING_ACCESS_KEY và KLING_SECRET_KEY trong tệp .env ở backend.",
                retryable=False,
                status_code=400,
            )
        if get_settings().is_free_only_audio:
            raise ProviderError(
                code="PAID_API_BLOCKED_FREE_ONLY",
                message="Đã chặn Kling Video API vì hệ thống đang ở chế độ FREE_ONLY (ALLOW_PAID_API_CALLS=false).",
                retryable=False,
                status_code=403,
            )
        raise ProviderError(
            code="PROVIDER_VERIFICATION_REQUIRED",
            message="Kling Video API cần xác minh endpoint theo gói tài khoản Kling cụ thể của bạn trước khi gọi tạo video tự động. Hãy dùng Google Veo hoặc Google Flow Handoff.",
            retryable=False,
            status_code=501,
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        if not self.is_configured():
            return ConnectionTestResult(
                ok=False,
                status="PENDING_CREDENTIALS",
                message="Chưa cấu hình KLING_ACCESS_KEY / KLING_SECRET_KEY trong .env.",
            )
        return ConnectionTestResult(
            ok=False,
            status="PENDING_VERIFICATION",
            message="Đã phát hiện khóa Kling nhưng endpoint thương mại cần cấu hình theo khu vực tài khoản.",
        )


# Explicit strategy class aliases per Feature Update — Google Flow Bridge
GeminiVideoApiProvider = GoogleVeoVideoProvider
KlingVideoApiProvider = KlingVideoProvider
