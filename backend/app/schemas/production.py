from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


# ==================== M6: Video Generation & Flow Handoff ====================


class VideoCapabilityResponse(BaseModel):
    provider_key: str
    display_name: str
    configured: bool
    default_model: str
    supported_aspect_ratios: list[str]
    supported_durations_sec: list[int]
    supported_resolutions: list[str]
    supports_image_to_video: bool
    supports_negative_prompt: bool
    supports_camera_control: bool
    supports_character_lock: bool
    max_takes_per_request: int
    notes: str


class VideoPreflightResponse(BaseModel):
    can_generate: bool
    provider_configured: bool
    active_inflight_jobs: int
    monthly_budget_usd: float | None = None
    month_requests_count: int
    pricing_notice: str
    warnings: list[str] = Field(default_factory=list)


class VideoTakeGenerateRequest(BaseModel):
    scene_id: str
    prompt: str = Field(..., min_length=3, max_length=3000)
    aspect_ratio: str = Field(default="16:9")
    duration_seconds: int = Field(default=6, ge=4, le=10)
    resolution: str = Field(default="720p")
    num_takes: int = Field(default=1, ge=1, le=2)
    use_scene_image: bool = Field(default=True)
    negative_prompt: str | None = Field(default=None, max_length=1000)
    model: str | None = None
    confirm_cost: bool = Field(
        default=False,
        description="Bắt buộc xác nhận chi phí trước khi gửi yêu cầu tạo video API.",
    )


class VideoTakeUpdateRequest(BaseModel):
    status: Literal["READY", "SELECTED", "REJECTED"] | None = None
    is_favorite: bool | None = None
    approval_locked: bool | None = None
    billing_source: Literal["SUBSCRIPTION_CREDITS", "API_BILLING", "EXTERNAL_PAID_CREDITS"] | None = None
    notes: str | None = Field(default=None, max_length=1000)


class VideoTakeResponse(BaseModel):
    id: str
    project_id: str
    scene_id: str
    scene_code: str | None = None
    scene_title: str | None = None
    job_id: str | None = None
    take_no: int
    provider: str
    model: str
    provider_task_id: str | None = None
    prompt: str
    parameters_json: dict[str, Any] = Field(default_factory=dict)
    asset_id: str | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    duration_ms: int | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    status: str
    is_favorite: bool
    approval_locked: bool = False
    billing_source: str = "SUBSCRIPTION_CREDITS"
    reference_asset_ids: list[str] = Field(default_factory=list)
    error_message: str | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class FlowHandoffExportResponse(BaseModel):
    project_id: str
    scene_id: str
    scene_code: str
    bundle_asset_id: str
    download_url: str
    filename: str
    included_reference_images: int
    prompt_text: str
    instructions: list[str]


class VideoSceneSummaryItem(BaseModel):
    id: str
    scene_order: int
    scene_code: str
    title: str
    duration_sec: int
    narration_text: str
    video_prompt: str
    image_prompt: str
    selected_image_asset_id: str | None = None
    selected_image_url: str | None = None
    selected_take_id: str | None = None
    takes_count: int = 0


class VideoWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    project_aspect_ratio: str
    capabilities: list[VideoCapabilityResponse]
    preflight: VideoPreflightResponse
    scenes: list[VideoSceneSummaryItem]
    takes: list[VideoTakeResponse]


# ==================== M7: Audio, Subtitles & FFmpeg Rendering ====================


class TTSVoiceResponse(BaseModel):
    voice_id: str
    label: str
    style_note: str
    language_support: str


class TTSGenerateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    text: str = Field(..., min_length=2, max_length=8000)
    scene_id: str | None = None
    speaker_name: str | None = Field(default="Người dẫn chuyện", max_length=120)
    voice_id: str = Field(default="Kore", max_length=120)
    language_code: str = Field(default="vi-VN", max_length=32)
    style_instruction: str | None = Field(default=None, max_length=500)
    multi_speaker_voices: dict[str, str] | None = None
    volume_db: float = Field(default=0.0, ge=-30.0, le=12.0)
    confirm_cost: bool = Field(default=False)


class AudioTrackUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    volume_db: float | None = Field(default=None, ge=-36.0, le=12.0)
    start_offset_ms: int | None = Field(default=None, ge=0)
    ducking_enabled: bool | None = None
    rights_note: str | None = Field(default=None, max_length=500)


class AudioTrackResponse(BaseModel):
    id: str
    project_id: str
    scene_id: str | None = None
    scene_code: str | None = None
    track_type: str
    title: str
    speaker_name: str | None = None
    voice_id: str | None = None
    provider: str
    model: str | None = None
    transcript_text: str
    asset_id: str | None = None
    audio_url: str | None = None
    duration_ms: int | None = None
    volume_db: float
    start_offset_ms: int
    ducking_enabled: bool
    rights_note: str | None = None
    status: str
    created_at: datetime


class SubtitleUpsertRequest(BaseModel):
    language: str = Field(default="vi", max_length=32)
    format: Literal["SRT", "ASS"] = "SRT"
    content_text: str | None = None
    auto_generate_from_scenes: bool = Field(default=False)
    burn_in: bool = Field(default=False)


class SubtitleTrackResponse(BaseModel):
    id: str
    project_id: str
    language: str
    format: str
    content_text: str
    asset_id: str | None = None
    download_url: str | None = None
    burn_in: bool
    updated_at: datetime


class RenderPresetSpec(BaseModel):
    preset_key: str
    label: str
    aspect_ratio: str
    width: int
    height: int
    fps: float
    note: str


class RenderEstimateResponse(BaseModel):
    scenes_count: int
    estimated_duration_sec: int
    source_max_resolution: str
    will_upscale: bool
    upscale_warning: str | None = None
    estimated_size_mb: float
    ffmpeg_available: bool
    voice_tracks_count: int
    music_tracks_count: int
    has_subtitles: bool


class RenderExecuteRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    preset: str = Field(default="16:9_1080P")
    burn_subtitles: bool = Field(default=False)
    audio_ducking: bool = Field(default=True)
    transition_type: Literal["CUT", "FADE"] = "CUT"


class RenderOutputResponse(BaseModel):
    id: str
    project_id: str
    project_title: str | None = None
    project_type: str | None = None
    job_id: str | None = None
    title: str
    preset: str
    aspect_ratio: str
    target_width: int
    target_height: int
    fps: float
    source_max_resolution: str | None = None
    upscaled: bool
    burn_subtitles: bool
    audio_ducking: bool
    transition_type: str
    asset_id: str | None = None
    video_url: str | None = None
    thumbnail_url: str | None = None
    duration_ms: int | None = None
    size_bytes: int
    video_codec: str | None = None
    audio_codec: str | None = None
    has_audio: bool
    render_engine: str = "FFMPEG"
    production_mode: str = "CINEMATIC_AI"
    ffmpeg_log: str
    status: str
    created_at: datetime


class AudioRenderWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    project_aspect_ratio: str
    tts_configured: bool
    tts_model: str
    ffmpeg_available: bool
    voices: list[TTSVoiceResponse]
    presets: list[RenderPresetSpec]
    tracks: list[AudioTrackResponse]
    subtitle: SubtitleTrackResponse | None = None
    renders: list[RenderOutputResponse]


# ==================== M8: AI Film Studio ====================


class FilmActItem(BaseModel):
    act_no: int = Field(..., ge=1, le=10)
    title: str
    summary: str


class FilmStoryBibleUpdateRequest(BaseModel):
    genre: str | None = None
    logline: str | None = None
    premise: str | None = None
    theme: str | None = None
    world_setting: str | None = None
    plot_summary: str | None = None
    acts_json: list[FilmActItem] | None = None
    ending_notes: str | None = None
    aspect_ratio_style: str | None = None
    director_notes: str | None = None


class FilmProjectCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    genre: str = Field(default="SCI_FI")
    aspect_ratio: str = Field(default="16:9")
    target_duration_sec: int = Field(default=180, ge=15, le=3600)
    logline: str = Field(default="")
    premise: str = Field(default="")
    world_setting: str = Field(default="")
    director_notes: str = Field(default="")


class FilmGenerateRequest(BaseModel):
    target_scenes: int = Field(default=5, ge=2, le=15)
    director_prompt: str | None = Field(default=None, max_length=1500)


class GeneratedFilmScreenplayScene(BaseModel):
    title: str
    duration_sec: int = Field(default=10, ge=3, le=120)
    location_heading: str = Field(default="NỘI · BỐI CẢNH CHÍNH · ĐÊM")
    action_description: str
    dialogue_text: str = ""
    shot_type: str = "Trung cảnh"
    camera_angle: str = "Ngang tầm mắt"
    camera_movement: str = "Tracking chậm"
    lighting: str = "Ánh sáng điện ảnh tương phản"
    mood: str = "Kịch tính"
    image_prompt: str
    video_prompt: str = ""


class GeneratedFilmCharacter(BaseModel):
    name: str
    role: str = ""
    appearance: str
    costume: str = ""
    personality: str = ""
    voice_profile: str = "Kore"


class GeneratedFilmLocation(BaseModel):
    name: str
    description: str
    lighting_palette: str = ""


class StructuredFilmScreenplayOutput(BaseModel):
    logline: str
    premise: str
    theme: str
    world_setting: str
    plot_summary: str
    acts: list[FilmActItem] = Field(default_factory=list)
    ending_notes: str = ""
    characters: list[GeneratedFilmCharacter] = Field(default_factory=list)
    locations: list[GeneratedFilmLocation] = Field(default_factory=list)
    scenes: list[GeneratedFilmScreenplayScene] = Field(..., min_length=2)


class FilmStoryBibleResponse(BaseModel):
    id: str
    project_id: str
    genre: str
    logline: str
    premise: str
    theme: str
    world_setting: str
    plot_summary: str
    acts_json: list[dict[str, Any]] = Field(default_factory=list)
    ending_notes: str
    aspect_ratio_style: str
    director_notes: str
    approval_status: str
    updated_at: datetime


class ContinuityIssueResponse(BaseModel):
    id: str
    project_id: str
    scene_id: str | None = None
    scene_code: str | None = None
    category: str
    severity: str
    title: str
    description: str
    suggested_fix: str
    resolved: bool
    created_at: datetime


class FilmWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    aspect_ratio: str
    target_duration_sec: int
    story_bible: FilmStoryBibleResponse
    characters: list[dict[str, Any]]
    locations: list[dict[str, Any]]
    visual_bibles: list[dict[str, Any]]
    scenes: list[dict[str, Any]]
    continuity_issues: list[ContinuityIssueResponse]
    renders_count: int


# ==================== M9: Backup, Restore & Diagnostics ====================


class BackupInfoResponse(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime
    files_count: int | None = None
    verified: bool | None = None
    manifest_summary: dict[str, Any] = Field(default_factory=dict)


class BackupVerifyResponse(BaseModel):
    filename: str
    ok: bool
    checked_files: int
    mismatched_files: list[str] = Field(default_factory=list)
    message: str


class BackupRestoreRequest(BaseModel):
    filename: str
    confirm_restore: bool = False


class BackupRestoreResponse(BaseModel):
    ok: bool
    filename: str
    restored_files: int
    message: str


class TempCleanupResponse(BaseModel):
    removed_files: int
    reclaimed_bytes: int
    message: str


class DiagnosticsResponse(BaseModel):
    generated_at_utc: datetime
    os_platform: str
    python_version: str
    app_version: str
    database_status: dict[str, Any]
    storage_status: dict[str, Any]
    ffmpeg_status: dict[str, Any]
    worker_status: dict[str, Any]
    providers_summary: list[dict[str, Any]]
    recent_logs_redacted: list[str]
