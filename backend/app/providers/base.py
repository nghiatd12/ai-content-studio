from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

TModel = TypeVar("TModel", bound=BaseModel)


class ProviderError(Exception):
    """Normalized provider exception with safe Vietnamese-facing error metadata."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        detail: str | None = None,
        retryable: bool = False,
        status_code: int = 502,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail
        self.retryable = retryable
        self.status_code = status_code


@dataclass(slots=True)
class ProviderCapabilities:
    provider_key: str
    display_name: str
    capability: str
    supports_structured_output: bool = False
    supports_multimodal: bool = False
    supports_streaming: bool = False
    notes: str = ""


@dataclass(slots=True)
class ProviderUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "raw": self.raw,
        }


@dataclass(slots=True)
class StructuredGenerationResult(Generic[TModel]):
    data: TModel
    model: str
    provider: str
    usage: ProviderUsage
    raw_text: str = ""


@dataclass(slots=True)
class ConnectionTestResult:
    ok: bool
    status: str
    message: str
    latency_ms: int | None = None
    available_models: list[str] = field(default_factory=list)


class TextGenerationProvider(ABC):
    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        temperature: float = 0.7,
    ) -> StructuredGenerationResult[TModel]:
        raise NotImplementedError

    @abstractmethod
    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        raise NotImplementedError


class ResearchProvider(ABC):
    """Interface reserved for grounded web research providers (future milestone)."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError


@dataclass(slots=True)
class GeneratedImageItem:
    image_bytes: bytes
    mime_type: str = "image/png"
    width: int | None = None
    height: int | None = None
    revised_prompt: str | None = None


@dataclass(slots=True)
class ImageGenerationResult:
    images: list[GeneratedImageItem]
    model: str
    provider: str
    usage: ProviderUsage


class ImageGenerationProvider(ABC):
    """Official image generation provider interface for M5 Visual Studio."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        raise NotImplementedError


@dataclass(slots=True)
class VideoCapabilitySpec:
    provider_key: str
    display_name: str
    supported_aspect_ratios: list[str]
    supported_durations_sec: list[int]
    supported_resolutions: list[str]
    supports_image_to_video: bool = True
    supports_negative_prompt: bool = True
    supports_camera_control: bool = False
    supports_character_lock: bool = False
    max_takes_per_request: int = 2
    notes: str = ""


@dataclass(slots=True)
class GeneratedVideoClip:
    file_path: str
    mime_type: str = "video/mp4"
    provider_task_id: str | None = None


@dataclass(slots=True)
class VideoGenerationResult:
    clips: list[GeneratedVideoClip]
    model: str
    provider: str
    provider_task_id: str | None = None
    usage: ProviderUsage = field(default_factory=ProviderUsage)


class VideoGenerationProvider(ABC):
    """Official video generation provider interface for M6 (Veo/Kling)."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def capability_spec(self) -> VideoCapabilitySpec:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        raise NotImplementedError


@dataclass(slots=True)
class TTSVoiceOption:
    voice_id: str
    label: str
    style_note: str
    language_support: str = "Đa ngôn ngữ (hỗ trợ Tiếng Việt)"


@dataclass(slots=True)
class AudioSynthesisResult:
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    model: str = ""
    provider: str = ""
    voice_id: str = ""
    usage: ProviderUsage = field(default_factory=ProviderUsage)


class AudioGenerationProvider(ABC):
    """Official TTS / Audio provider interface for M7."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def list_voices(self) -> list[TTSVoiceOption]:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        raise NotImplementedError


class TranscriptionProvider(ABC):
    """Interface reserved for standalone transcription providers."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError


class VideoAnalysisProvider(ABC):
    """Multimodal video understanding provider for Video Reference Lab (M2)."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def is_configured(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def analyze_video(
        self,
        *,
        video_path: str | None,
        system_instruction: str,
        prompt: str,
        response_schema: type[TModel],
        model: str | None = None,
        keyframe_paths: list[str] | None = None,
        is_cancelled: Any | None = None,
    ) -> StructuredGenerationResult[TModel]:
        raise NotImplementedError
