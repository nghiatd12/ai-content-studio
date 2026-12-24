from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ProductionModeLiteral = Literal[
    "MOTION_GRAPHICS",
    "CINEMATIC_AI",
    "REAL_FOOTAGE",
    "FLAT_VECTOR_MUSIC_VIDEO",
    "EXPLAINER_2D",
    "STYLIZED_3D_STORY",
]
TransitionLiteral = Literal["FADE", "SLIDE_LEFT", "SLIDE_UP", "ZOOM_IN", "WIPE", "CUT"]
BackdropLiteral = Literal[
    "TECH_CITY",
    "SUBWAY_TRAIN",
    "DEV_WORKSPACE",
    "DATA_GRID",
    "COSMOS_GRADIENT",
    "FOOTAGE_ONLY",
]
TimeOfDayLiteral = Literal["DAWN", "DAY", "SUNSET", "NIGHT", "NEON_NIGHT"]
ParticleLiteral = Literal["NONE", "BOKEH", "CODE_RAIN", "STARS", "RAIN_STREAKS"]


class MotionThemeSpec(BaseModel):
    palette_id: str = "obsidian-cyber"
    bg_primary: str = "#0B1020"
    bg_secondary: str = "#171C34"
    accent_primary: str = "#8B7CFF"
    accent_secondary: str = "#55B8C8"
    text_primary: str = "#F3F5F8"
    text_muted: str = "#9AA4B2"
    cinematic_grade: str = "OBSIDIAN_CYBER"


class MotionBackdropSpec(BaseModel):
    type: BackdropLiteral = "TECH_CITY"
    time_of_day: TimeOfDayLiteral = "NEON_NIGHT"
    parallax_speed: float = Field(default=1.0, ge=0.0, le=3.0)
    particles: ParticleLiteral = "BOKEH"


class MotionMediaLayerSpec(BaseModel):
    asset_url: str | None = None
    media_type: Literal["NONE", "VIDEO", "IMAGE"] = "NONE"
    fit: Literal["COVER", "CONTAIN"] = "COVER"
    ken_burns: Literal["NONE", "ZOOM_IN", "ZOOM_OUT", "PAN_LEFT", "PAN_RIGHT"] = "NONE"
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    overlay_dim: float = Field(default=0.35, ge=0.0, le=0.9)


class MotionTypographySpec(BaseModel):
    kicker: str | None = None
    headline: str = Field(..., min_length=1, max_length=240)
    subheadline: str | None = None
    animation: Literal["SPRING_UP", "WORD_POP", "TYPEWRITER", "SLIDE_SPLIT"] = "WORD_POP"
    position: Literal["TOP", "CENTER", "LOWER_THIRD"] = "TOP"
    highlight_words: list[str] = Field(default_factory=list)


class MotionHudSpec(BaseModel):
    time_badge: str | None = None
    show_scene_code: bool = True
    show_progress_bar: bool = True


class MotionSceneSpec(BaseModel):
    scene_id: str
    scene_code: str
    title: str
    duration_sec: float = Field(default=5.0, ge=1.5, le=30.0)
    narration_text: str = ""
    renderer: Literal[
        "SVG_2D",
        "THREE_2D_IN_3D",
        "FLAT_VECTOR_MV",
        "LAYERED_2_5D",
        "PREMIUM_3D_CARTOON",
        "EXPLAINER_2D",
        "STYLIZED_3D_STORY",
    ] = "SVG_2D"
    transition_in: TransitionLiteral = "FADE"
    backdrop: MotionBackdropSpec = Field(default_factory=MotionBackdropSpec)
    media_layer: MotionMediaLayerSpec = Field(default_factory=MotionMediaLayerSpec)
    actors: list[dict[str, Any]] = Field(default_factory=list)
    three_scene: dict[str, Any] | None = None
    flat_vector_scene: dict[str, Any] | None = None
    layered_25d_scene: dict[str, Any] | None = None
    cartoon_3d_scene: dict[str, Any] | None = None
    explainer_2d_scene: dict[str, Any] | None = None
    look_dev: dict[str, Any] | None = None
    typography: MotionTypographySpec
    hud: MotionHudSpec = Field(default_factory=MotionHudSpec)


class SubtitleCueSpec(BaseModel):
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    text: str


class MotionSubtitleSpec(BaseModel):
    enabled: bool = True
    style: Literal["KARAOKE_PILL", "CINEMATIC_BAR", "MINIMAL_BOTTOM"] = "KARAOKE_PILL"
    cues: list[SubtitleCueSpec] = Field(default_factory=list)


class MotionAudioSpec(BaseModel):
    voiceover_url: str | None = None
    voiceover_volume: float = Field(default=1.0, ge=0.0, le=1.5)
    song_url: str | None = None
    song_volume: float = Field(default=1.0, ge=0.0, le=1.5)
    music_url: str | None = None
    music_volume: float = Field(default=0.24, ge=0.0, le=1.0)
    sfx_url: str | None = None
    sfx_volume: float = Field(default=0.55, ge=0.0, le=1.2)
    duck_music_during_voice: bool = True
    fade_out_sec: float = Field(default=1.5, ge=0.0, le=6.0)


class MotionMusicSyncSpec(BaseModel):
    enabled: bool = False
    bpm: float = 108.0
    beat_markers_sec: list[float] = Field(default_factory=list)
    waveform_peaks: list[float] = Field(default_factory=list)
    visualizer_style: Literal["SPECTRUM_BARS", "WAVE_RIBBON", "PULSE_RING", "NONE"] = "SPECTRUM_BARS"
    lyrics_style: Literal["KARAOKE_SWEEP", "LYRIC_FOCUS_CENTER", "CINEMATIC_LYRIC_STACK"] = "KARAOKE_SWEEP"
    timing_source: str = "UNSYNCED"
    lyrics_cues: list[dict[str, Any]] = Field(default_factory=list)
    hybrid_segments: list[dict[str, Any]] = Field(default_factory=list)


class MotionCompositionPayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    production_mode: ProductionModeLiteral = "MOTION_GRAPHICS"
    audio_mode: Literal["MUSIC_VIDEO", "NARRATION", "HYBRID"] = "NARRATION"
    width: int = Field(default=1080, ge=360, le=3840)
    height: int = Field(default=1920, ge=360, le=3840)
    fps: Literal[15, 24, 30, 60] = 30
    show_debug_hud: bool = False
    theme: MotionThemeSpec = Field(default_factory=MotionThemeSpec)
    audio: MotionAudioSpec = Field(default_factory=MotionAudioSpec)
    subtitles: MotionSubtitleSpec = Field(default_factory=MotionSubtitleSpec)
    caption_overlay: dict[str, Any] | None = None
    music_sync: MotionMusicSyncSpec = Field(default_factory=MotionMusicSyncSpec)
    scenes: list[MotionSceneSpec] = Field(default_factory=list)


class StructuredAIMotionSceneItem(BaseModel):
    scene_code: str
    headline: str
    subheadline: str = ""
    kicker: str = ""
    highlight_words: list[str] = Field(default_factory=list)
    typography_animation: Literal["SPRING_UP", "WORD_POP", "TYPEWRITER", "SLIDE_SPLIT"] = "WORD_POP"
    typography_position: Literal["TOP", "CENTER", "LOWER_THIRD"] = "TOP"
    transition_in: TransitionLiteral = "FADE"
    backdrop_type: BackdropLiteral = "TECH_CITY"
    time_of_day: TimeOfDayLiteral = "DAWN"
    particles: ParticleLiteral = "BOKEH"
    developer_pose: Literal[
        "NONE", "COMMUTE", "CODING", "COFFEE_BREAK", "DEBUGGING", "DEPLOY_CELEBRATE", "WALKING"
    ] = "CODING"
    developer_mood: Literal["FOCUSED", "TIRED", "HAPPY", "EXCITED"] = "FOCUSED"
    include_moving_train: bool = False
    floating_icons: list[
        Literal["CODE", "TERMINAL", "GIT", "COFFEE", "BUG", "ROCKET", "CLOCK", "CPU", "CHECK"]
    ] = Field(default_factory=list)
    terminal_lines: list[str] = Field(default_factory=list)
    terminal_label: str = ""
    time_badge: str = ""


class StructuredAIMotionPlan(BaseModel):
    cinematic_grade: str = "OBSIDIAN_CYBER"
    accent_primary: str = "#8B7CFF"
    accent_secondary: str = "#55B8C8"
    scenes: list[StructuredAIMotionSceneItem] = Field(default_factory=list)


class RemotionGenerateConfigRequest(BaseModel):
    production_mode: ProductionModeLiteral = "MOTION_GRAPHICS"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[30, 60] = 30
    use_ai: bool = True
    style_direction: str | None = Field(default=None, max_length=1000)


class RemotionUpdateRequest(BaseModel):
    production_mode: ProductionModeLiteral
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[30, 60] = 30
    composition: MotionCompositionPayload


class RemotionApproveRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=500)


class RemotionRenderRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    aspect_ratio: Literal["9:16", "16:9"] | None = None
    fps: Literal[30, 60] | None = None
    production_mode: ProductionModeLiteral | None = None


class RemotionRuntimeStatus(BaseModel):
    node_available: bool
    node_version: str | None = None
    remotion_installed: bool
    remotion_version: str | None = None
    browser_executable: str | None = None
    ffmpeg_available: bool
    license_note: str
    ready_to_render: bool


class RemotionCompositionRecordResponse(BaseModel):
    id: str
    project_id: str
    production_mode: ProductionModeLiteral
    aspect_ratio: str
    width: int
    height: int
    fps: int
    approval_status: str
    version_no: int
    total_duration_sec: float
    total_frames: int
    composition: MotionCompositionPayload
    updated_at: datetime


class RemotionWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_aspect_ratio: str
    runtime: RemotionRuntimeStatus
    composition_record: RemotionCompositionRecordResponse
    available_voiceovers: list[dict[str, Any]] = Field(default_factory=list)
    available_music: list[dict[str, Any]] = Field(default_factory=list)
    selected_takes_count: int = 0
    scenes_count: int = 0
    recent_remotion_renders: list[dict[str, Any]] = Field(default_factory=list)
