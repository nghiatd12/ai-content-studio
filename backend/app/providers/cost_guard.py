"""Fail-closed FREE_ONLY guard for Gemini text and video-analysis calls.

Gemini text generation and Files-API video analysis are billed per token
unless the API key belongs to a Google AI Studio project on the free tier
(no billing account linked). The backend cannot verify that reliably, so the
user must declare it explicitly with ``GEMINI_BILLING_TIER=FREE_TIER``.

Decision table (evaluated before any network call):

* Paid calls fully enabled (``AUDIO_MODE`` != FREE_ONLY *and*
  ``ALLOW_PAID_PROVIDERS=true`` *and* ``ALLOW_PAID_API_CALLS=true``) -> allow.
* FREE_ONLY and ``GEMINI_BILLING_TIER=FREE_TIER`` -> allow (declared 0 USD).
* FREE_ONLY and tier ``PAID``, ``UNKNOWN``, empty or unrecognised -> block.

This module never enables billing and never changes any setting.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.providers.base import ProviderError

FREE_TIER = "FREE_TIER"
PAID_TIER = "PAID"
UNKNOWN_TIER = "UNKNOWN"
_KNOWN_TIERS = {FREE_TIER, PAID_TIER, UNKNOWN_TIER}


@dataclass(frozen=True, slots=True)
class GeminiCallDecision:
    allowed: bool
    reason: str
    billing_tier: str
    free_only: bool


def normalize_billing_tier(raw: str | None) -> str:
    value = (raw or "").strip().upper()
    return value if value in _KNOWN_TIERS else UNKNOWN_TIER


def evaluate_gemini_call(settings: Settings | None = None) -> GeminiCallDecision:
    s = settings or get_settings()
    tier = normalize_billing_tier(getattr(s, "gemini_billing_tier", None))
    free_only = bool(s.is_free_only_audio)
    if not free_only:
        return GeminiCallDecision(True, "PAID_CALLS_EXPLICITLY_ENABLED", tier, free_only)
    if tier == FREE_TIER:
        return GeminiCallDecision(True, "FREE_TIER_DECLARED", tier, free_only)
    if tier == PAID_TIER:
        return GeminiCallDecision(False, "FREE_ONLY_BLOCKS_PAID_TIER", tier, free_only)
    return GeminiCallDecision(False, "FREE_ONLY_BILLING_UNKNOWN", tier, free_only)


def assert_gemini_call_allowed(service_label: str, settings: Settings | None = None) -> None:
    """Raise ProviderError (HTTP 403) unless a billable Gemini call is permitted."""
    decision = evaluate_gemini_call(settings)
    if decision.allowed:
        return
    raise ProviderError(
        code="PAID_API_BLOCKED_FREE_ONLY",
        message=(
            f"Đã chặn {service_label} vì hệ thống đang ở chế độ FREE_ONLY và chưa xác nhận "
            "GEMINI_API_KEY thuộc gói miễn phí. Nếu key thuộc dự án Google AI Studio KHÔNG liên kết "
            "thanh toán, đặt GEMINI_BILLING_TIER=FREE_TIER trong .env rồi khởi động lại backend."
        ),
        detail=f"reason={decision.reason}; billing_tier={decision.billing_tier}",
        retryable=False,
        status_code=403,
    )
