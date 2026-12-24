from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.providers.base import ConnectionTestResult


@dataclass(slots=True)
class MusicProviderSpec:
    provider_key: str
    display_name: str
    api_status: str  # OFFICIAL_API | MANUAL_HANDOFF | LOCAL_ONLY
    cost_classification: str  # FREE_LOCAL | FREE_WEB_MANUAL | PAID_DISABLED
    is_active_in_current_mode: bool
    disabled_reason: str | None
    # 7 mandatory Free-Only Policy transparency flags
    is_free: bool
    requires_subscription: bool
    requires_prepaid_credits: bool
    requires_api_billing: bool
    commercial_usage_allowed: bool
    download_allowed: bool
    api_available: bool
    # Capabilities
    supports_vocals: bool
    supports_instrumental: bool
    supports_vietnamese_lyrics: bool
    vietnamese_vocal_quality_note: str
    supports_word_timestamps: bool
    genres: list[str]
    max_duration_sec: int
    pricing_note: str
    commercial_rights_note: str
    requires_paid_api: bool
    default_model: str
    is_configured: bool
    credential_env_var: str | None = None
    external_url: str | None = None


@dataclass(slots=True)
class MusicGenerationRequestSpec:
    title: str
    lyrics: str
    style_prompt: str
    genre: str
    mood: str
    vocal_style: str
    tempo_bpm: int = 108
    duration_sec: int = 45
    instrumental_only: bool = False
    language: str = "vi"
    model: str | None = None


@dataclass(slots=True)
class MusicGenerationResult:
    audio_bytes: bytes
    mime_type: str
    file_extension: str
    provider: str
    model: str
    duration_ms: int | None = None
    lyrics_timings: list[dict[str, Any]] | None = None
    rights_note: str = ""
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class IMusicGenerationProvider(ABC):
    """Independent interface for AI/Manual/Local Music Generation (vocals + instrumental).

    STRICT RULES:
    - TTS narration providers MUST NOT implement this interface or fake singing vocals.
    - Paid API providers MUST NOT execute when AUDIO_MODE=FREE_ONLY / ALLOW_PAID_API_CALLS=false.
    """

    @property
    @abstractmethod
    def spec(self) -> MusicProviderSpec:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        raise NotImplementedError

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        raise NotImplementedError
