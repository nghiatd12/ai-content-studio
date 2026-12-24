from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AudioModeLiteral = Literal["MUSIC_VIDEO", "NARRATION", "HYBRID"]
TimingSourceLiteral = Literal["UNSYNCED", "AUDIO_ANALYSIS_DRAFT", "USER_EDITED", "PROVIDER_SYNCED"]
AudioRoleLiteral = Literal[
    "SONG_FULL",
    "SONG_VOCAL",
    "INSTRUMENTAL",
    "VOICEOVER",
    "DIALOGUE",
    "MUSIC",
    "SFX",
]


class LyricSectionItem(BaseModel):
    section_id: str
    label: str = Field(..., min_length=1, max_length=80)  # e.g. Verse 1, Chorus, Bridge
    lines: list[str] = Field(default_factory=list)


class WordTimingItem(BaseModel):
    word: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)


class LyricLineTimingItem(BaseModel):
    line_id: str
    section_label: str = ""
    text: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    words: list[WordTimingItem] = Field(default_factory=list)


class HybridSegmentItem(BaseModel):
    segment_id: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    mode: Literal["SINGING", "NARRATION", "DIALOGUE", "INSTRUMENTAL"] = "SINGING"
    note: str = ""


class MusicTimelinePayload(BaseModel):
    timing_source: TimingSourceLiteral = "UNSYNCED"
    estimated_bpm: float | None = None
    duration_ms: int | None = None
    sample_rate: int | None = None
    channels: int | None = None
    audio_codec: str | None = None
    analyzer_engine: str | None = None
    waveform_peaks: list[float] = Field(default_factory=list)
    onset_markers_sec: list[float] = Field(default_factory=list)
    beat_markers_sec: list[float] = Field(default_factory=list)
    segments: list[dict[str, Any]] = Field(default_factory=list)
    lyrics_timings: list[LyricLineTimingItem] = Field(default_factory=list)
    scene_sync_markers: list[dict[str, Any]] = Field(default_factory=list)
    hybrid_segments: list[HybridSegmentItem] = Field(default_factory=list)


class StructuredLyricsOutput(BaseModel):
    suggested_title: str
    music_prompt: str
    musical_key: str = "C Major"
    suggested_bpm: int = Field(default=108, ge=55, le=190)
    sections: list[LyricSectionItem] = Field(default_factory=list)
    originality_note: str = "Lời bài hát sáng tác mới 100%, không sao chép ca từ hay nghệ sĩ khác."


class GenerateLyricsRequest(BaseModel):
    theme: str | None = Field(default=None, max_length=2000)
    genre: str = Field(default="V-Pop / Modern Pop", max_length=80)
    mood: str = Field(default="Truyền cảm hứng, hiện đại", max_length=120)
    vocal_style: str = Field(default="Giọng nữ trong trẻo, giàu cảm xúc", max_length=120)
    tempo_bpm: int = Field(default=108, ge=55, le=190)
    language: str = Field(default="vi", max_length=32)
    target_duration_sec: int = Field(default=45, ge=15, le=300)
    instrumental_only: bool = False
    custom_instruction: str | None = Field(default=None, max_length=1500)


class UpdateLyricsRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    genre: str | None = Field(default=None, max_length=80)
    mood: str | None = Field(default=None, max_length=120)
    vocal_style: str | None = Field(default=None, max_length=120)
    tempo_bpm: int | None = Field(default=None, ge=55, le=190)
    musical_key: str | None = Field(default=None, max_length=32)
    target_duration_sec: int | None = Field(default=None, ge=15, le=300)
    instrumental_only: bool | None = None
    music_prompt: str | None = None
    sections: list[LyricSectionItem] | None = None
    restore_version_no: int | None = None


class ApproveMusicStepRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=500)
    track_id: str | None = None


class GenerateMusicRequest(BaseModel):
    provider_key: str = Field(default="google_lyria_music", max_length=64)
    model: str | None = Field(default=None, max_length=128)
    instrumental_only: bool | None = None
    confirm_cost: bool = False
    confirm_original_rights: bool = False


class UpdateTimelineRequest(BaseModel):
    timing_source: TimingSourceLiteral = "USER_EDITED"
    estimated_bpm: float | None = None
    beat_markers_sec: list[float] | None = None
    lyrics_timings: list[LyricLineTimingItem] | None = None
    scene_sync_markers: list[dict[str, Any]] | None = None
    hybrid_segments: list[HybridSegmentItem] | None = None


class UpdateAudioModeRequest(BaseModel):
    audio_mode: AudioModeLiteral


class MusicProviderCatalogItem(BaseModel):
    provider_key: str
    display_name: str
    api_status: str
    cost_classification: str = "FREE_WEB_MANUAL"  # FREE_LOCAL | FREE_WEB_MANUAL | PAID_DISABLED
    is_active_in_current_mode: bool = True
    disabled_reason: str | None = None
    is_free: bool = True
    requires_subscription: bool = False
    requires_prepaid_credits: bool = False
    requires_api_billing: bool = False
    commercial_usage_allowed: bool = False
    download_allowed: bool = True
    api_available: bool = False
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


class FreeNarrationProviderItem(BaseModel):
    provider_key: str
    display_name: str
    cost_classification: str
    is_active_in_current_mode: bool
    disabled_reason: str | None = None
    is_free: bool
    requires_subscription: bool
    requires_prepaid_credits: bool
    requires_api_billing: bool
    commercial_usage_allowed: bool
    download_allowed: bool
    api_available: bool
    supports_vietnamese: bool
    notes: str


class FreeOnlyPolicyStatus(BaseModel):
    audio_mode: str = "FREE_ONLY"
    allow_paid_providers: bool = False
    allow_paid_api_calls: bool = False
    enable_auto_billing: bool = False
    is_free_only: bool = True


class PasteLyricsRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    raw_lyrics_text: str = Field(..., min_length=2, max_length=12000)
    music_prompt: str | None = Field(default=None, max_length=2000)


class ManualMusicHandoffResponse(BaseModel):
    cost_classification: str = "FREE_WEB_MANUAL"
    title: str
    genre: str
    tempo_bpm: int
    mood: str
    musical_key: str
    suggested_instruments: list[str]
    arrangement_description: str
    music_prompt: str
    google_ai_studio_lyrics_prompt: str
    export_text: str
    external_web_tools: list[dict[str, str]]


class SongProjectResponse(BaseModel):
    id: str
    project_id: str
    title: str
    genre: str
    mood: str
    vocal_style: str
    tempo_bpm: int
    musical_key: str
    language: str
    target_duration_sec: int
    instrumental_only: bool
    lyrics_sections: list[LyricSectionItem]
    full_lyrics_text: str
    music_prompt: str
    lyrics_approval_status: str
    music_approval_status: str
    version_no: int
    versions_history: list[dict[str, Any]]
    originality_check: dict[str, Any]
    selected_song_track_id: str | None = None
    timeline: MusicTimelinePayload
    updated_at: datetime


class MusicStudioWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    audio_mode: AudioModeLiteral
    free_only_policy: FreeOnlyPolicyStatus
    song_project: SongProjectResponse
    audio_tracks: list[dict[str, Any]]
    music_providers: list[MusicProviderCatalogItem]  # Active providers in current mode
    disabled_paid_providers: list[MusicProviderCatalogItem] = Field(default_factory=list)
    narration_providers: list[FreeNarrationProviderItem] = Field(default_factory=list)
    copyright_notice: str
    tts_separation_notice: str
