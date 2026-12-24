from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

VisualStyleKey = Literal[
    "FLAT_VECTOR_2D",
    "CINEMATIC_2_5D_ILLUSTRATION",
    "PREMIUM_3D_CARTOON",
    "ORIGINAL_ANIME_INSPIRED",
    "PHOTOREALISTIC_CINEMATIC",
    "MODERN_INFOGRAPHIC",
    "PAINTERLY_ILLUSTRATION",
    "REALISTIC_DAILY_VLOG",
]

ShotCompositionType = Literal[
    "WIDE_ESTABLISHING",
    "MEDIUM",
    "CLOSE_UP",
    "EXTREME_CLOSE_UP",
    "OVER_THE_SHOULDER",
    "BIRDS_EYE",
    "LOW_ANGLE",
    "HIGH_ANGLE",
    "TRACKING",
    "DOLLY_IN",
    "DOLLY_OUT",
    "ORBIT",
    "FOREGROUND_COMPOSITION",
    "SYMMETRICAL",
    "DIAGONAL",
]

AssetCategoryType = Literal[
    "CHARACTER",
    "ENVIRONMENT",
    "BACKGROUND",
    "OBJECT",
    "PROP",
    "ILLUSTRATION",
    "SVG_GRAPHIC",
    "PNG_TRANSPARENT",
    "TEXTURE",
    "REFERENCE_FRAME",
    "VFX",
]


class LookDevSpec(BaseModel):
    exposure: float = Field(default=0.0, ge=-1.0, le=1.0)
    contrast: float = Field(default=1.0, ge=0.6, le=1.6)
    saturation: float = Field(default=1.0, ge=0.0, le=1.8)
    temperature: float = Field(default=0.0, ge=-1.0, le=1.0)
    tint: float = Field(default=0.0, ge=-1.0, le=1.0)
    color_grading: str = Field(default="NATURAL", max_length=64)
    bloom: float = Field(default=0.15, ge=0.0, le=1.0)
    depth_of_field: float = Field(default=0.15, ge=0.0, le=1.0)
    vignette: float = Field(default=0.22, ge=0.0, le=1.0)
    film_grain: float = Field(default=0.05, ge=0.0, le=1.0)
    ambient_lighting: float = Field(default=0.5, ge=0.0, le=1.0)
    shadows: float = Field(default=0.0, ge=-1.0, le=1.0)
    highlights: float = Field(default=0.0, ge=-1.0, le=1.0)


class VisualStyleBlueprintSpec(BaseModel):
    style_key: VisualStyleKey
    label: str
    tagline: str
    recommended_renderer: Literal["FLAT_VECTOR_MV", "LAYERED_2_5D", "PREMIUM_3D_CARTOON", "THREE_2D_IN_3D"]
    art_direction: str
    visual_language: str
    color_palette: list[str]
    lighting: str
    composition: str
    texture: str
    character_design: str
    environment_design: str
    camera_language: str
    motion_style: str
    typography: str
    background_treatment: str
    transition_style: str
    default_look_dev: LookDevSpec
    vector_clean_mode: bool = False


class CreativeDirectorBriefRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=300)
    script: str = Field(default="", max_length=15000)
    target_audience: str = Field(default="Khán giả trẻ yêu công nghệ & nghệ thuật số", max_length=255)
    video_duration_sec: int = Field(default=30, ge=6, le=300)
    platform: Literal["TIKTOK", "YOUTUBE", "SHORTS", "REELS"] = "TIKTOK"
    selected_style_key: VisualStyleKey = "CINEMATIC_2_5D_ILLUSTRATION"
    selected_reference_styles: list[str] = Field(default_factory=list)
    desired_emotions: list[str] = Field(default_factory=lambda: ["Truyền cảm hứng", "Kinh ngạc"])
    use_gemini_if_available: bool = False
    # Creative Memory bindings
    reference_video_ids: list[str] = Field(default_factory=list)
    style_blueprint_ids: list[str] = Field(default_factory=list)
    character_bible_ids: list[str] = Field(default_factory=list)
    environment_bible_ids: list[str] = Field(default_factory=list)
    color_palette_override: list[str] = Field(default_factory=list)
    shot_presets: list[str] = Field(default_factory=list)
    animation_presets: list[str] = Field(default_factory=list)


class VisualCreativeBriefResponse(BaseModel):
    id: str
    project_id: str
    style_key: str
    style_blueprint_id: str | None = None
    title: str
    generation_source: str
    approval_status: str
    version_no: int
    input_context: dict[str, Any]
    brief: dict[str, Any]
    creative_memory_refs: dict[str, Any]
    look_dev: LookDevSpec
    updated_at: datetime


class CharacterBibleUpsertRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    character_identity: str = ""
    facial_features: str = ""
    hair: str = ""
    clothing: str = ""
    body_proportions: str = ""
    color_palette: list[str] = Field(default_factory=list)
    art_style: VisualStyleKey = "CINEMATIC_2_5D_ILLUSTRATION"
    reference_images: list[str] = Field(default_factory=list)
    expression_sheet: list[str] = Field(default_factory=lambda: ["Bình tĩnh", "Hào hứng", "Ngạc nhiên", "Tập trung"])
    pose_sheet: list[str] = Field(default_factory=lambda: ["Đứng quan sát", "Bước đi", "Chỉ tay sáng tạo", "Ngồi làm việc"])
    voice_profile: str = ""
    is_reusable_library: bool = True


class EnvironmentBibleUpsertRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    location: str = ""
    architecture: str = ""
    lighting: str = ""
    weather: str = "Trong lành"
    time_of_day: str = "Hoàng hôn vàng"
    background_objects: list[str] = Field(default_factory=list)
    depth_layers: list[str] = Field(default_factory=lambda: ["Bầu trời", "Nền xa", "Trung cảnh kiến trúc", "Tiền cảnh tạo chiều sâu"])
    color_palette: list[str] = Field(default_factory=list)
    atmosphere: str = ""
    reference_frames: list[str] = Field(default_factory=list)
    is_reusable_library: bool = True


class KeyframeCandidatesGenerateRequest(BaseModel):
    scene_id: str | None = None
    scene_label: str = Field(default="Cảnh chính", max_length=120)
    style_key: VisualStyleKey = "CINEMATIC_2_5D_ILLUSTRATION"
    shot_type: ShotCompositionType = "WIDE_ESTABLISHING"
    prompt: str = Field(..., min_length=4, max_length=3000)
    asset_category: AssetCategoryType = "ILLUSTRATION"
    provider: Literal["LocalAssetProvider", "ManualImageImportProvider", "GoogleImageProvider"] = "LocalAssetProvider"
    num_candidates: int = Field(default=3, ge=1, le=3)
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    character_bible_id: str | None = None
    environment_bible_id: str | None = None
    style_blueprint_id: str | None = None
    usage_rights_note: str = Field(default="Tài nguyên nguyên bản tạo cục bộ (FREE_LOCAL)", max_length=255)
    confirm_paid_api: bool = False


class KeyframeCandidateItem(BaseModel):
    id: str
    asset_id: str
    image_url: str
    scene_id: str | None = None
    provider: str
    model: str
    prompt: str
    asset_category: str
    style_blueprint_id: str | None = None
    project_id: str
    reference_images: list[str] = Field(default_factory=list)
    generation_version: int = 1
    usage_rights_note: str | None = None
    resolution: str
    status: str
    revision_note: str | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class KeyframeCandidateCompareResponse(BaseModel):
    project_id: str
    scene_id: str | None = None
    candidates: list[KeyframeCandidateItem]
    differences_summary: list[str]
    recommended_candidate_id: str | None = None
    has_approved_keyframe: bool


class KeyframeCandidateDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT", "REVISE"] = "APPROVE"
    revision_note: str | None = Field(default=None, max_length=1000)


class ShotDiversityItem(BaseModel):
    scene_code: str
    title: str
    style_key: str
    shot_type: str
    subject_position: str
    camera_motion: str
    environment_name: str
    has_approved_keyframe: bool


class ShotDiversityReportResponse(BaseModel):
    project_id: str
    total_scenes: int
    unique_shot_types: int
    unique_styles: int
    consecutive_shot_repeats: int
    consecutive_position_repeats: int
    diversity_score_pct: int
    status: Literal["PASS", "WARNING", "FAIL"]
    warnings: list[str]
    recommendations: list[str]
    scenes: list[ShotDiversityItem]


class VisualQACheckItem(BaseModel):
    check_key: str
    label: str
    status: Literal["PASS", "WARNING", "FAIL"]
    detail: str
    evidence: str | None = None


class VisualQAReportResponse(BaseModel):
    project_id: str
    overall_status: Literal["PASS", "PASS_WITH_WARNINGS", "FAIL"]
    checks: list[VisualQACheckItem]
    warnings_count: int
    fails_count: int
    contact_sheet_url: str | None = None
    contact_sheet_path: str | None = None


class MultiStyleShowcaseBuildRequest(BaseModel):
    title: str = Field(default="Showcase Đa Dạng Thị Giác (3 Phong Cách M10.4)", max_length=255)
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[15, 24, 30] = 30
    require_approved_keyframes: bool = True
    scene_duration_sec: float = Field(default=6.0, ge=3.0, le=15.0)
    look_dev_overrides: dict[str, LookDevSpec] = Field(default_factory=dict)


class MultiStyleRenderRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    resolution_mode: Literal["PREVIEW_720P", "FINAL_1080P"] = "PREVIEW_720P"
    aspect_ratio: Literal["9:16", "16:9"] = "9:16"
    fps: Literal[15, 24, 30] = 30
    require_approved_keyframes: bool = True
