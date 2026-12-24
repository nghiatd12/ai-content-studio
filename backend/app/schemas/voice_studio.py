from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class AudioQACheckItem(BaseModel):
    check_key: str
    label_vi: str
    status: Literal["PASS", "WARN", "FAIL"]
    measured_value: str
    detail_vi: str


class AudioQAReportOut(BaseModel):
    overall_status: Literal["PASS", "WARN", "FAIL"]
    sample_rate_hz: int
    duration_sec: float
    peak_dbfs: float
    rms_dbfs: float
    clipped_samples: int
    silence_ratio_pct: float
    leading_silence_sec: float
    trailing_silence_sec: float
    pronunciation_status: Literal["PENDING_REVIEW", "APPROVED", "NEEDS_EDIT"] = "PENDING_REVIEW"
    checks: list[AudioQACheckItem] = Field(default_factory=list)


class LocalTTSSynthesizeRequest(BaseModel):
    provider_key: Literal["korvatts_local", "zerotts_local"] = "korvatts_local"
    voice_id: str = Field(default="bao_kim", max_length=64)
    title: str = Field(default="Giọng thuyết minh tiếng Việt (Local CPU)", max_length=255)
    text: str = Field(..., min_length=1, max_length=6000)
    sentences: list[str] | None = Field(
        default=None,
        description="Optional sentence-level list; joined cleanly with natural pauses for narration.",
    )
    speed: float = Field(default=1.02, ge=0.75, le=1.35)
    intended_use: Literal["NARRATION", "DIALOGUE", "SINGING"] = "NARRATION"
    voice_clone_authorized: bool = Field(
        default=False,
        description="Voice cloning of real individuals is blocked unless explicitly authorized; built-in voices do not clone.",
    )
    scene_id: str | None = None
    auto_normalize: bool = True


class VoiceTrackProcessRequest(BaseModel):
    trim_start_ms: int = Field(default=0, ge=0)
    trim_end_ms: int | None = Field(default=None, ge=0)
    normalize_lufs: bool = True
    target_lufs: float = Field(default=-16.0, ge=-24.0, le=-12.0)
    noise_reduction: bool = False
    new_title: str | None = None


class PronunciationReviewRequest(BaseModel):
    pronunciation_status: Literal["PENDING_REVIEW", "APPROVED", "NEEDS_EDIT"]
    review_note: str | None = None


class VoiceTrackOut(BaseModel):
    id: str
    project_id: str
    scene_id: str | None = None
    track_type: str
    title: str
    voice_id: str | None = None
    provider: str
    model: str | None = None
    transcript_text: str
    asset_id: str | None = None
    audio_url: str | None = None
    duration_ms: int | None = None
    volume_db: float
    ducking_enabled: bool
    rights_note: str | None = None
    approval_status: str
    waveform: list[float] = Field(default_factory=list)
    qa_report: AudioQAReportOut | None = None
    sidecar_metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class VoiceStudioWorkspaceOut(BaseModel):
    project_id: str
    free_only_policy: dict[str, Any]
    sidecar_health: dict[str, Any]
    providers: list[dict[str, Any]]
    audacity_workflow: dict[str, Any]
    tracks: list[VoiceTrackOut]
