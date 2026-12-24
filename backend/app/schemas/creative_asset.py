from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ProviderCategoryLiteral = Literal[
    "FREE_LOCAL",
    "FREE_WEB_MANUAL",
    "SUBSCRIPTION_INCLUDED",
    "PAID_DISABLED",
]

CreationMethodLiteral = Literal["MANUAL", "API", "LOCAL"]

AssetOriginLiteral = Literal[
    "IMPORTED_AI_IMAGE",
    "PROGRAMMATIC_SVG",
    "INKSCAPE_SVG",
    "KRITA_RASTER",
    "USER_UPLOAD",
    "LOCAL_ASSET",
]

AssetRoleLiteral = Literal[
    "CHARACTER",
    "CHARACTER_SHEET",
    "EXPRESSION",
    "POSE",
    "ENVIRONMENT_BG",
    "ENVIRONMENT_MG",
    "ENVIRONMENT_FG",
    "OBJECT",
    "PROP",
    "ILLUSTRATION",
]

CommercialUsageStatusLiteral = Literal[
    "UNVERIFIED",
    "PERSONAL_ONLY",
    "ALLOWED_WITH_ATTRIBUTION",
    "COMMERCIAL_VERIFIED",
]

LightingVariantLiteral = Literal["NEUTRAL", "DAY", "SUNSET", "NIGHT"]
ApprovalStatusLiteral = Literal["DRAFT", "APPROVED", "REJECTED"]


class ExternalImageProviderInfo(BaseModel):
    provider_key: str
    display_name: str
    provider_category: ProviderCategoryLiteral
    website_url: str | None = None
    creation_method: CreationMethodLiteral
    is_free_only_allowed: bool = True
    supports_svg: bool = False
    supports_transparency: bool = True
    download_guidance_vi: str
    license_warning_vi: str
    automation_note_vi: str


class ImagePromptBuildRequest(BaseModel):
    provider_key: str = "google_ai_studio_manual"
    asset_role: AssetRoleLiteral = "CHARACTER"
    subject_name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(default="", max_length=2000)
    art_style: str = Field(default="2D Flat Vector Explainer / Cartoon Clean Outlines", max_length=255)
    aspect_ratio: str = Field(default="9:16", max_length=32)
    lighting_variant: LightingVariantLiteral = "DAY"
    expression_tag: str | None = None
    pose_tag: str | None = None
    transparent_backdrop_hint: bool = True
    bible_id: str | None = None


class ImagePromptBuildResponse(BaseModel):
    provider_key: str
    provider_display_name: str
    provider_category: ProviderCategoryLiteral
    website_url: str | None = None
    prompt_en: str
    prompt_vi_summary: str
    negative_prompt_hint: str
    recommended_aspect_ratio: str
    download_guidance_vi: str
    license_warning_vi: str


class ImageQACheckItem(BaseModel):
    check_key: str
    label_vi: str
    status: Literal["PASS", "WARN", "FAIL"]
    detail_vi: str


class ImageQAReportOut(BaseModel):
    overall_status: Literal["PASS", "WARN", "FAIL"]
    checks: list[ImageQACheckItem] = Field(default_factory=list)
    user_approval_required: bool = True


class CreativeAssetOut(BaseModel):
    id: str
    project_id: str
    asset_id: str
    bible_id: str | None = None
    scene_id: str | None = None
    title: str
    asset_role: str
    asset_origin: str
    origin_badge_vi: str
    provider: str
    provider_category: str
    model: str | None = None
    source_url: str | None = None
    original_prompt: str
    reference_asset_ids: list[str] = Field(default_factory=list)
    creation_method: str
    license_note: str
    commercial_usage_status: str
    aspect_ratio: str
    width: int | None = None
    height: int | None = None
    has_transparency: bool
    expression_tag: str | None = None
    pose_tag: str | None = None
    lighting_variant: str
    svg_layers: dict[str, Any] = Field(default_factory=dict)
    version_no: int
    approval_status: str
    qa_report: dict[str, Any] = Field(default_factory=dict)
    mime_type: str
    size_bytes: int
    asset_url: str
    created_at: datetime
    updated_at: datetime


class CreativeAssetMetadataUpdate(BaseModel):
    title: str | None = None
    asset_role: AssetRoleLiteral | None = None
    asset_origin: AssetOriginLiteral | None = None
    bible_id: str | None = None
    scene_id: str | None = None
    model: str | None = None
    source_url: str | None = None
    original_prompt: str | None = None
    reference_asset_ids: list[str] | None = None
    license_note: str | None = None
    commercial_usage_status: CommercialUsageStatusLiteral | None = None
    aspect_ratio: str | None = None
    expression_tag: str | None = None
    pose_tag: str | None = None
    lighting_variant: LightingVariantLiteral | None = None
    approval_status: ApprovalStatusLiteral | None = None


class SvgColorEditRequest(BaseModel):
    color_replacements: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of old hex color (e.g. #2563EB) to new hex color (e.g. #10B981)",
    )
    new_title: str | None = None


class SvgExportPngRequest(BaseModel):
    width: int = Field(default=1024, ge=128, le=4096)
    height: int = Field(default=1024, ge=128, le=4096)


class FreeBgRemoveRequest(BaseModel):
    tolerance: int = Field(default=32, ge=4, le=120)
    corner_sample: bool = True


class GenerateProgrammaticSvgCharacterRequest(BaseModel):
    bible_id: str | None = None
    title: str = Field(default="Nhân vật hướng dẫn SVG (Inkscape-ready)", max_length=255)
    shirt_color: str = Field(default="#2563EB", max_length=16)
    hat_color: str = Field(default="#FACC15", max_length=16)
    skin_color: str = Field(default="#F6C89F", max_length=16)
    pants_color: str = Field(default="#334155", max_length=16)
    pose_tag: str = Field(default="STANDING", max_length=64)
    expression_tag: str = Field(default="FRIENDLY", max_length=64)


class BindApprovedEnvironmentToSceneRequest(BaseModel):
    creative_asset_id: str
    scene_id: str


class CreativeAssetStudioWorkspaceOut(BaseModel):
    project_id: str
    free_only_policy: dict[str, Any]
    providers: list[ExternalImageProviderInfo]
    vector_and_raster_tools: list[dict[str, Any]]
    assets: list[CreativeAssetOut]
    character_bibles: list[dict[str, Any]]
    environment_bibles: list[dict[str, Any]]
    scenes: list[dict[str, Any]]
