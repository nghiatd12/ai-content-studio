from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.production import VideoTakeResponse

BillingSource = Literal["SUBSCRIPTION_CREDITS", "API_BILLING", "EXTERNAL_PAID_CREDITS"]


class FlowReferenceAssetItem(BaseModel):
    asset_id: str
    label: str
    url: str
    kind: str  # SCENE_KEYFRAME | VISUAL_BIBLE | LOCATION_BIBLE | PROJECT_REFERENCE


class FlowCharacterRefItem(BaseModel):
    bible_id: str
    name: str
    description: str
    costume: str = ""
    locked: bool = True
    reference_asset_id: str | None = None
    reference_image_url: str | None = None


class FlowScenePackagePreview(BaseModel):
    scene_id: str
    scene_order: int
    scene_code: str
    scene_title: str
    duration_sec: int
    aspect_ratio: str
    prepared_prompt: str
    narration_text: str
    camera_notes: str
    model_recommendation: str
    image_references: list[FlowReferenceAssetItem] = Field(default_factory=list)
    character_references: list[FlowCharacterRefItem] = Field(default_factory=list)
    takes_count: int = 0
    selected_take_id: str | None = None
    has_locked_approved_take: bool = False


class FlowBridgeWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    project_aspect_ratio: str
    flow_url: str
    default_provider_key: str
    prefer_google_flow_subscription: bool
    enable_paid_video_api: bool
    subscription_takes_count: int
    api_takes_count: int
    scenes: list[FlowScenePackagePreview] = Field(default_factory=list)
    takes: list[VideoTakeResponse] = Field(default_factory=list)
    limitation_notice: str


class FlowScenePackageExportResponse(BaseModel):
    project_id: str
    scene_id: str
    scene_code: str
    bundle_asset_id: str
    download_url: str
    filename: str
    flow_url: str
    prepared_prompt: str
    aspect_ratio: str
    duration_sec: int
    model_recommendation: str
    included_image_refs: int
    included_character_refs: int
    instructions: list[str]


class FlowProjectExportResponse(BaseModel):
    project_id: str
    project_title: str
    bundle_asset_id: str
    download_url: str
    filename: str
    flow_url: str
    scenes_exported: int
    total_reference_files: int
    instructions: list[str]


class FlowBatchImportItemResult(BaseModel):
    filename: str
    ok: bool
    scene_id: str | None = None
    scene_code: str | None = None
    take: VideoTakeResponse | None = None
    mapping_reason: str = ""
    error: str | None = None


class FlowBatchImportResponse(BaseModel):
    project_id: str
    billing_source: str
    imported_count: int
    failed_count: int
    preserved_approved_takes: int
    results: list[FlowBatchImportItemResult] = Field(default_factory=list)


class TakeoutImportedVideoItem(BaseModel):
    archive_path: str
    scene_id: str
    scene_code: str
    take: VideoTakeResponse
    extracted_prompt: str | None = None
    extracted_model: str | None = None
    mapping_reason: str


class TakeoutImportedImageItem(BaseModel):
    archive_path: str
    asset_id: str
    asset_url: str
    label: str
    width: int | None = None
    height: int | None = None
    extracted_prompt: str | None = None
    matched_character: str | None = None


class TakeoutUnrecognizedItem(BaseModel):
    archive_path: str
    reason: str


class TakeoutArchiveImportResponse(BaseModel):
    project_id: str
    archive_filename: str
    billing_source: str
    imported_videos: list[TakeoutImportedVideoItem] = Field(default_factory=list)
    imported_images: list[TakeoutImportedImageItem] = Field(default_factory=list)
    unrecognized_entries: list[TakeoutUnrecognizedItem] = Field(default_factory=list)
    metadata_files_parsed: int = 0
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime
