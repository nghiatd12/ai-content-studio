from __future__ import annotations

from datetime import datetime
from math import isfinite
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


# ==================== 1. Reference Intelligence (VIDEO.md) ====================


class ShotBreakdownItem(BaseModel):
    shot_index: int
    start_sec: float
    end_sec: float
    timestamp_label: str
    origin_hypothesis: Literal["FILMED", "AI_GENERATED", "CODED_MOTION", "UNKNOWN"] = "UNKNOWN"
    composition: str
    subject: str
    camera_angle: str
    camera_movement: str
    lighting: str
    color: str
    motion: str
    editing: str
    sound: str
    creative_technique: str
    evidence_confidence: str = "OBSERVED"


class VideoMdResponse(BaseModel):
    reference_id: str
    analysis_id: str
    reference_title: str
    shot_count: int
    shots: list[ShotBreakdownItem]
    markdown_content: str
    evidence_warning: str


# ==================== 2. Creative Memory (STYLE_BLUEPRINT.md) ====================


class StyleBlueprintSpec(BaseModel):
    art_direction: str = ""
    visual_identity: str = ""
    color_palette: list[str] = Field(default_factory=list)
    lighting: str = ""
    character_design_principles: str = ""
    environment_style: str = ""
    camera_language: str = ""
    movement_style: str = ""
    editing_pace: str = ""
    typography: str = ""
    sound_design: str = ""
    transition_techniques: str = ""
    non_copying_guardrail: str = (
        "Chỉ học kỹ thuật dàn dựng, bảng màu, nhịp dựng và ngôn ngữ camera ở mức khái quát; "
        "tuyệt đối không sao chép nguyên văn kịch bản, nhân vật có bản quyền hay tài sản video nguồn."
    )


class StyleBlueprintCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    collection_id: str | None = None
    source_reference_ids: list[str] = Field(default_factory=list)
    blueprint: StyleBlueprintSpec | None = None
    markdown_override: str | None = None


class StyleBlueprintUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    blueprint: StyleBlueprintSpec | None = None
    markdown_content: str | None = None
    change_note: str | None = Field(default=None, max_length=255)
    restore_version_no: int | None = None


class StyleBlueprintApproveRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=500)


class StyleBlueprintResponse(BaseModel):
    id: str
    collection_id: str | None = None
    title: str
    version_no: int
    approval_status: str
    blueprint: StyleBlueprintSpec
    markdown_content: str
    versions_history: list[dict[str, Any]]
    source_reference_ids: list[str]
    created_at: datetime
    updated_at: datetime


# ==================== 3. Shot Director & Reusable Character/Environment Library ====================


class ShotPlanSpec(BaseModel):
    shot_size: str = "Trung cảnh (Medium Shot)"
    camera_angle: str = "Ngang tầm mắt (Eye-level)"
    camera_movement: Literal[
        "ESTABLISHING_WIDE",
        "MEDIUM_SHOT",
        "CLOSE_UP",
        "EXTREME_CLOSE_UP",
        "OVER_THE_SHOULDER",
        "TRACKING_SHOT",
        "DOLLY_IN",
        "DOLLY_OUT",
        "ORBIT_SHOT",
        "LOW_ANGLE",
        "HIGH_ANGLE",
        "STATIC",
        "PAN_LEFT",
        "PAN_RIGHT",
        "CRANE_UP",
        "ORBIT",
        "PARALLAX_DRIFT",
    ] = "DOLLY_IN"
    lens_fov: int = Field(default=42, ge=24, le=85)
    depth_parallax_strength: float = Field(default=0.75, ge=0.0, le=2.0)
    lighting_mood: str = "Cinematic Neon Dawn"
    atmosphere: Literal["CLEAR", "SOFT_FOG", "NEON_HAZE", "SUNSET_GLOW", "STARLIGHT"] = "NEON_HAZE"
    renderer_engine: Literal["SVG_2D", "THREE_2D_IN_3D"] = "THREE_2D_IN_3D"
    transition_in: Literal["FADE", "SLIDE_LEFT", "SLIDE_UP", "ZOOM_IN", "WIPE", "CUT"] = "FADE"
    director_notes: str = ""


class ReusableLibraryItemCreateRequest(BaseModel):
    project_id: str
    bible_type: Literal["CHARACTER", "ENVIRONMENT", "LOCATION", "VISUAL"] = "CHARACTER"
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    spec: dict[str, Any] = Field(default_factory=dict)
    is_reusable_library: bool = True
    locked: bool = False


class ReusableLibraryItemResponse(BaseModel):
    id: str
    project_id: str
    bible_type: str
    name: str
    description: str
    is_reusable_library: bool
    spec: dict[str, Any]
    locked: bool
    reference_image_url: str | None = None
    updated_at: datetime


# ==================== 4. Caption Engine (words.json + captions.ass) ====================


class WordTimestampEntry(BaseModel):
    word: str = Field(..., min_length=1, max_length=100)
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    highlight: bool = False

    @model_validator(mode="after")
    def validate_word_and_time(self) -> "WordTimestampEntry":
        if not self.word.strip() or any(ord(char) < 32 and char not in "\\t" for char in self.word):
            raise ValueError("Từ phụ đề không được rỗng hoặc chứa ký tự điều khiển.")
        if not isfinite(self.start_sec) or not isfinite(self.end_sec) or self.end_sec <= self.start_sec:
            raise ValueError("Mỗi từ phải có thời gian hữu hạn và end_sec lớn hơn start_sec.")
        return self


class CaptionStyleSpec(BaseModel):
    position: Literal["TOP", "CENTER", "LOWER_THIRD", "BOTTOM"] = "BOTTOM"
    font_family: Literal["BE_VIETNAM_PRO", "SYSTEM_SANS"] = "BE_VIETNAM_PRO"
    font_size: int = Field(default=68, ge=18, le=120)
    max_chars_per_line: int = Field(default=24, ge=8, le=48)
    max_lines: int = Field(default=2, ge=1, le=3)
    entry_effect: Literal["NONE", "FADE", "SLIDE_UP", "POP", "TYPEWRITER"] = "POP"


class CaptionGroupItem(BaseModel):
    group_index: int = Field(..., ge=1)
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)
    text: str = Field(..., min_length=1, max_length=500)
    words: list[WordTimestampEntry] = Field(default_factory=list, max_length=100)
    line_break_after: list[int] = Field(default_factory=list, max_length=99)

    @model_validator(mode="after")
    def validate_group(self) -> "CaptionGroupItem":
        if not self.text.strip():
            raise ValueError("Nội dung cụm phụ đề không được để trống.")
        if "\n" in self.text or "\r" in self.text:
            raise ValueError("Không chèn ký tự xuống dòng trực tiếp vào text; hãy dùng line_break_after.")
        if not isfinite(self.start_sec) or not isfinite(self.end_sec) or self.end_sec <= self.start_sec:
            raise ValueError("Cụm phụ đề phải có thời gian hữu hạn và end_sec lớn hơn start_sec.")
        if not self.words:
            raise ValueError("Mỗi cụm phụ đề cần ít nhất một từ có timestamp.")
        breaks = self.line_break_after
        if breaks != sorted(set(breaks)) or any(index < 0 or index >= len(self.words) - 1 for index in breaks):
            raise ValueError("Điểm ngắt dòng phải tăng dần và nằm giữa các từ trong cụm.")
        return self


class CaptionBuildRequest(BaseModel):
    title: str = Field(default="Phụ đề động tiếng Việt", max_length=255)
    transcript_text: str | None = Field(default=None, max_length=20000)
    preset: Literal["TIKTOK_BOLD_POP", "CINEMATIC_CLEAN", "NEON_KARAOKE"] = "TIKTOK_BOLD_POP"
    grouping_mode: Literal["SEMANTIC_PHRASE", "GROUP_1_3_WORDS", "SENTENCE"] = "SEMANTIC_PHRASE"
    words_per_group: int = Field(default=4, ge=1, le=8)
    highlighted_keywords: list[str] = Field(default_factory=list)
    total_duration_sec: float | None = Field(default=None, ge=1.0, le=600.0)
    timing_source: Literal["PROVIDER_SYNCED", "AUDIO_ANALYSIS_DRAFT", "USER_EDITED"] = "AUDIO_ANALYSIS_DRAFT"
    explicit_words: list[WordTimestampEntry] | None = Field(default=None, max_length=2000)
    style: CaptionStyleSpec = Field(default_factory=CaptionStyleSpec)
    approve_transcript: bool = False


class CaptionUpdateRequest(BaseModel):
    title: str | None = None
    preset: Literal["TIKTOK_BOLD_POP", "CINEMATIC_CLEAN", "NEON_KARAOKE"] | None = None
    grouping_mode: Literal["SEMANTIC_PHRASE", "GROUP_1_3_WORDS", "SENTENCE"] | None = None
    timing_source: Literal["PROVIDER_SYNCED", "AUDIO_ANALYSIS_DRAFT", "USER_EDITED"] | None = None
    highlighted_keywords: list[str] | None = None
    words: list[WordTimestampEntry] | None = Field(default=None, max_length=2000)
    groups: list[CaptionGroupItem] | None = Field(default=None, max_length=2000)
    style: CaptionStyleSpec | None = None
    original_transcript: str | None = None
    approve_transcript: bool | None = None
    approve_proofread: bool | None = None


class CaptionSemanticAudit(BaseModel):
    verbatim_preserved: bool
    unicode_nfc_valid: bool
    broken_compounds_count: int
    dangling_connectors_count: int
    warnings: list[str] = Field(default_factory=list)


class CaptionTrackResponse(BaseModel):
    id: str
    project_id: str
    title: str
    preset: str
    grouping_mode: str
    timing_source: str
    timing_provenance_note: str
    proofread_status: str
    original_transcript: str = ""
    transcript_approved: bool = False
    semantic_audit: CaptionSemanticAudit | None = None
    word_count: int
    words: list[WordTimestampEntry]
    groups: list[CaptionGroupItem]
    style: CaptionStyleSpec = Field(default_factory=CaptionStyleSpec)
    highlighted_keywords: list[str]
    ass_content: str
    words_json_url: str | None = None
    captions_ass_url: str | None = None
    updated_at: datetime


# ==================== 5. Hardware Profile, Dual Render & QA Report ====================


class HardwareProfileResponse(BaseModel):
    gpu_name: str
    total_ram_gb: float
    cuda_available: bool
    recommended_preset: str
    recommended_three_concurrency: int
    gl_backend: str
    high_res_1440p_warning: str
    optimization_rules: list[str]


class RenderQACheckItem(BaseModel):
    check_key: str
    label: str
    status: Literal["PASS", "WARNING", "FAIL"]
    detail: str


class RenderQAReportResponse(BaseModel):
    overall_status: Literal["PASS", "PASS_WITH_WARNINGS", "FAIL"]
    hardware_profile: HardwareProfileResponse
    checks: list[RenderQACheckItem]
    markdown_report: str


class DualRenderRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    preset_key: Literal["PREVIEW_540P", "TIKTOK_1080P", "YOUTUBE_1080P", "HIGH_VERTICAL_1440P"] = "TIKTOK_1080P"
    fps: Literal[15, 24, 30, 60] = 30
    production_mode: Literal[
        "MOTION_GRAPHICS",
        "CINEMATIC_AI",
        "REAL_FOOTAGE",
        "FLAT_VECTOR_MUSIC_VIDEO",
    ] = "MOTION_GRAPHICS"
    render_clean_master: bool = True
    render_captioned_final: bool = True
    confirm_high_res_on_igpu: bool = False
    allow_unproofread_captions: bool = False


class DualRenderResponse(BaseModel):
    preset_key: str
    target_width: int
    target_height: int
    fps: int
    clean_master: dict[str, Any] | None = None
    captioned_final: dict[str, Any] | None = None
    qa_report: RenderQAReportResponse
    report_markdown_path: str | None = None


# ==================== 6. M10.2 Storyboard Quality Audit, Contact Sheet & Per-Scene Review ====================


class StoryboardAuditCriterion(BaseModel):
    criterion_key: str
    label: str
    status: Literal["PASS", "WARNING", "FAIL"]
    detail: str


class StoryboardQualityAuditResponse(BaseModel):
    project_id: str
    overall_status: Literal["PASS", "PASS_WITH_WARNINGS", "FAIL"]
    scene_count: int
    unique_cameras: int
    unique_environments: int
    criteria: list[StoryboardAuditCriterion]
    scene_scores: list[dict[str, Any]]


class SceneReviewUpdateRequest(BaseModel):
    review_status: Literal["PENDING", "APPROVED", "NEEDS_REVISION"] | None = None
    camera_shot_type: str | None = None
    character_pose: str | None = None
    environment_preset: str | None = None
    action_summary: str | None = None
    regenerate_variation: bool = False


class ScenePreviewResponse(BaseModel):
    project_id: str
    scene_id: str
    scene_code: str
    review_status: str
    preview_video_url: str | None = None
    still_image_url: str | None = None
    duration_sec: float
    width: int
    height: int


class ContactSheetResponse(BaseModel):
    project_id: str
    scene_count: int
    contact_sheet_url: str
    contact_sheet_path: str
    scenes: list[dict[str, Any]]


# ==================== 7. M10.3 Flat Vector Music Video Engine ====================


class FlatVectorLyricSectionInput(BaseModel):
    section_type: Literal["INTRO", "VERSE", "PRE_CHORUS", "CHORUS", "BRIDGE", "OUTRO"] = "VERSE"
    label: str = ""
    lines: list[str] = Field(default_factory=list)
    duration_sec: float = Field(default=8.0, ge=2.0, le=30.0)
    color_key: str | None = None
    layout: str | None = None
    typography_style: str | None = None
    transition: str | None = None
    highlight_words: list[str] = Field(default_factory=list)


class FlatVectorGenerateRequest(BaseModel):
    topic: str | None = Field(default=None, max_length=300)
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    fps: Literal[30, 60] = 30
    bpm: float | None = Field(default=None, ge=50.0, le=220.0)
    style_blueprint_id: str | None = None
    motif_asset: str = "AnimatedTrain"
    palette_cycle: list[str] = Field(default_factory=list)
    custom_sections: list[FlatVectorLyricSectionInput] = Field(default_factory=list)


class FlatVectorStylePresetSaveRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(default="", max_length=1500)
    color_presets: list[str] = Field(default_factory=list)
    typography_presets: list[str] = Field(default_factory=list)
    asset_collection: list[str] = Field(default_factory=list)
    animation_presets: list[str] = Field(default_factory=list)
    scene_templates: list[str] = Field(default_factory=list)
    transition_presets: list[str] = Field(default_factory=list)
    music_sync_settings: dict[str, Any] = Field(default_factory=dict)
    approve_immediately: bool = True


class FlatVectorDualAspectRenderRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    fps: Literal[15, 24, 30] = 30
    render_preview_first: bool = False
    render_horizontal_16_9: bool = True
    render_vertical_9_16: bool = True
    style_blueprint_id: str | None = None


class FlatVectorDualAspectRenderResponse(BaseModel):
    project_id: str
    production_mode: str = "FLAT_VECTOR_MUSIC_VIDEO"
    preview_render: dict[str, Any] | None = None
    horizontal_16_9: dict[str, Any] | None = None
    vertical_9_16: dict[str, Any] | None = None
    qa_horizontal: RenderQAReportResponse | None = None
    qa_vertical: RenderQAReportResponse | None = None
    report_markdown_path: str | None = None
