from __future__ import annotations

from typing import Any

from app.providers.base import (
    ConnectionTestResult,
    ProviderCapabilities,
    ProviderError,
    VideoCapabilitySpec,
    VideoGenerationProvider,
    VideoGenerationResult,
)

GOOGLE_FLOW_URL = "https://labs.google/fx/tools/flow"


class GoogleFlowManualProvider(VideoGenerationProvider):
    """Primary human-in-the-loop Video Generation Provider for Google AI Pro subscribers.

    IMPORTANT LIMITATION:
    - Google Flow has NO public API for consuming personal Google AI Pro subscription credits.
    - This provider NEVER performs browser automation, cookie/session injection, or undocumented API calls.
    - Workflow: AI Content Studio prepares prompts + reference packages -> user opens Google Flow
      in their own browser -> generates clips with Google AI Pro subscription credits -> downloads
      MP4/ZIP -> imports back into AI Content Studio for take selection & FFmpeg post-production.
    """

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="google_flow_manual",
            display_name="Google Flow Bridge (Google AI Pro Subscription)",
            capability="VIDEO",
            supports_structured_output=False,
            supports_multimodal=True,
            supports_streaming=False,
            notes=(
                "Quy trình tạo video chính dành cho gói Google AI Pro (human-in-the-loop): "
                "xuất gói prompt + ảnh tham chiếu, mở Google Flow bằng tài khoản cá nhân và nhập lại clip MP4. "
                "Không tính phí API billing, không dùng browser automation."
            ),
        )

    def capability_spec(self) -> VideoCapabilitySpec:
        return VideoCapabilitySpec(
            provider_key="google_flow_manual",
            display_name="Google Flow Bridge (Google AI Pro Subscription)",
            supported_aspect_ratios=["16:9", "9:16", "1:1"],
            supported_durations_sec=[4, 6, 8, 10],
            supported_resolutions=["720p", "1080p"],
            supports_image_to_video=True,
            supports_negative_prompt=False,
            supports_camera_control=False,
            supports_character_lock=True,
            max_takes_per_request=4,
            notes=(
                f"Mở trực tiếp {GOOGLE_FLOW_URL} bằng tài khoản Google AI Pro cá nhân. "
                "Dùng Subscription Credits của bạn, 0 USD phí Gemini/Veo API."
            ),
        )

    def is_configured(self) -> bool:
        return True

    def generate_videos(self, **kwargs: Any) -> VideoGenerationResult:
        raise ProviderError(
            code="MANUAL_WORKFLOW_REQUIRED",
            message=(
                "GoogleFlowManualProvider hoạt động theo quy trình Human-in-the-loop để tận dụng credit gói Google AI Pro: "
                "hãy xuất Flow Generation Package, mở https://labs.google/fx/tools/flow bằng tài khoản cá nhân rồi nhập lại MP4."
            ),
            retryable=False,
            status_code=400,
        )

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True,
            status="READY",
            latency_ms=0,
            message=(
                f"Google Flow Bridge sẵn sàng (Human-in-the-loop tại {GOOGLE_FLOW_URL}). "
                "Tận dụng credit Google AI Pro Subscription, không tính phí API."
            ),
            available_models=["google-flow-subscription"],
        )
