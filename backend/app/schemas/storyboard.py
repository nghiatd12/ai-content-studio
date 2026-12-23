from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


# --- Structured Gemini output schemas for Storyboard generation ---


class GeneratedSceneItem(BaseModel):
    title: str = Field(..., description="Tên ngắn gọn, rõ nghĩa của cảnh (tiếng Việt).")
    duration_sec: int = Field(default=8, ge=2, le=120, description="Thời lượng đề xuất (giây).")
    narration_text: str = Field(..., description="Lời thoại / voiceover tương ứng cho cảnh này.")
    visual_description: str = Field(..., description="Mô tả chi tiết hình ảnh diễn ra trong khung hình.")
    shot_type: str = Field(default="Trung cảnh", description="Cỡ cảnh (VD: Cận cảnh, Trung cảnh, Toàn cảnh, Macro).")
    camera_angle: str = Field(default="Ngang tầm mắt", description="Góc máy (VD: Ngang tầm mắt, Góc thấp, Góc cao, Trên đỉnh).")
    camera_movement: str = Field(default="Tĩnh", description="Chuyển động máy (VD: Tĩnh, Push-in chậm, Pan ngang, Dolly).")
    subject_movement: str = Field(default="", description="Chuyển động của chủ thể / yếu tố trong khung hình.")
    lighting: str = Field(default="", description="Ánh sáng & tương phản chủ đạo.")
    composition: str = Field(default="", description="Bố cục khung hình (quy tắc 1/3, dẫn mắt, tiền cảnh/hậu cảnh).")
    mood: str = Field(default="", description="Tâm trạng / sắc thái cảm xúc của cảnh.")
    image_prompt: str = Field(..., description="Prompt tạo ảnh keyframe chi tiết bằng tiếng Anh (rõ chủ thể, ánh sáng, bố cục, phong cách).")
    video_prompt: str = Field(default="", description="Prompt gợi ý chuyển động video cho M6 (tiếng Anh, rõ chuyển động máy và chủ thể).")


class GeneratedBibleItem(BaseModel):
    bible_type: Literal["CHARACTER", "LOCATION", "VISUAL"] = Field(default="VISUAL")
    name: str
    description: str
    prompt_keywords: str = ""
    color_palette: str = ""
    lighting_notes: str = ""


class StructuredStoryboardOutput(BaseModel):
    change_summary: str = Field(default="Phân rã kịch bản thành danh sách phân cảnh có cấu trúc.")
    scenes: list[GeneratedSceneItem] = Field(..., min_length=1)
    suggested_bibles: list[GeneratedBibleItem] = Field(default_factory=list)


# --- Storyboard & Scene Request / Response Schemas ---


class StoryboardGenerateRequest(BaseModel):
    preserve_approved: bool = Field(
        default=True,
        description="Giữ nguyên toàn bộ các cảnh đã duyệt, không ghi đè.",
    )
    target_scene_count: int | None = Field(default=None, ge=2, le=30)
    visual_direction: str | None = Field(default=None, max_length=1000)
    auto_create_bibles: bool = Field(default=True)
    model: str | None = None


class SceneCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    duration_sec: int = Field(default=8, ge=1, le=300)
    narration_text: str = Field(default="")
    visual_description: str = Field(default="")
    shot_type: str = Field(default="Trung cảnh", max_length=120)
    camera_angle: str = Field(default="Ngang tầm mắt", max_length=120)
    camera_movement: str = Field(default="Tĩnh", max_length=120)
    subject_movement: str = Field(default="")
    lighting: str = Field(default="", max_length=160)
    composition: str = Field(default="", max_length=160)
    mood: str = Field(default="", max_length=120)
    image_prompt: str = Field(default="")
    video_prompt: str = Field(default="")
    insert_after_scene_id: str | None = None


class SceneUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    duration_sec: int | None = Field(default=None, ge=1, le=300)
    narration_text: str | None = None
    visual_description: str | None = None
    shot_type: str | None = Field(default=None, max_length=120)
    camera_angle: str | None = Field(default=None, max_length=120)
    camera_movement: str | None = Field(default=None, max_length=120)
    subject_movement: str | None = None
    lighting: str | None = Field(default=None, max_length=160)
    composition: str | None = Field(default=None, max_length=160)
    mood: str | None = Field(default=None, max_length=120)
    image_prompt: str | None = None
    video_prompt: str | None = None


class SceneReorderRequest(BaseModel):
    scene_ids: list[str] = Field(..., min_length=1)


class SceneSplitRequest(BaseModel):
    split_narration_at: int | None = Field(
        default=None,
        ge=0,
        description="Vị trí ký tự chia lời thoại (bỏ trống sẽ tự chia đôi theo câu/giữa đoạn).",
    )


class SceneMergeRequest(BaseModel):
    first_scene_id: str
    second_scene_id: str


class StoryboardApproveRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=1000)


class StoryboardRestoreRequest(BaseModel):
    version_no: int = Field(..., ge=1)


class SceneResponse(BaseModel):
    id: str
    storyboard_id: str
    project_id: str
    scene_order: int
    scene_code: str
    start_sec: int
    end_sec: int
    title: str
    duration_sec: int
    narration_text: str
    visual_description: str
    shot_type: str
    camera_angle: str
    camera_movement: str
    subject_movement: str
    lighting: str
    composition: str
    mood: str
    image_prompt: str
    video_prompt: str
    approval_status: str
    selected_image_asset_id: str | None = None
    selected_image_url: str | None = None
    candidates_count: int = 0
    created_at: datetime
    updated_at: datetime


class StoryboardVersionResponse(BaseModel):
    id: str
    version_no: int
    change_summary: str | None = None
    scenes_count: int
    generation_metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ProjectBibleCreateRequest(BaseModel):
    bible_type: Literal["CHARACTER", "LOCATION", "VISUAL"] = "CHARACTER"
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(default="")
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    locked: bool = False


class ProjectBibleUpdateRequest(BaseModel):
    bible_type: Literal["CHARACTER", "LOCATION", "VISUAL"] | None = None
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    attributes_json: dict[str, Any] | None = None
    locked: bool | None = None
    reference_asset_id: str | None = None


class ProjectBibleResponse(BaseModel):
    id: str
    project_id: str
    bible_type: str
    name: str
    description: str
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    reference_asset_id: str | None = None
    reference_image_url: str | None = None
    locked: bool
    created_at: datetime
    updated_at: datetime


class StoryboardDetailResponse(BaseModel):
    id: str
    project_id: str
    project_title: str
    project_status: str
    project_aspect_ratio: str
    has_script: bool
    script_approval_status: str | None = None
    current_version_no: int
    approval_status: str
    total_duration_sec: int
    approved_scenes_count: int
    scenes: list[SceneResponse] = Field(default_factory=list)
    versions: list[StoryboardVersionResponse] = Field(default_factory=list)
    bibles: list[ProjectBibleResponse] = Field(default_factory=list)
    updated_at: datetime


# --- Visual Studio Request / Response Schemas ---


class VisualReferenceAssetResponse(BaseModel):
    asset_id: str
    label: str
    original_filename: str | None = None
    mime_type: str
    width: int | None = None
    height: int | None = None
    size_bytes: int
    url: str
    source_kind: str  # PROJECT_REFERENCE | BIBLE_REFERENCE
    bible_id: str | None = None
    bible_type: str | None = None
    created_at: datetime


class VisualGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=4000)
    scene_id: str | None = None
    bible_id: str | None = None
    aspect_ratio: str = Field(default="16:9", max_length=16)
    num_candidates: int = Field(default=2, ge=1, le=4)
    style_hint: str | None = Field(default=None, max_length=1000)
    reference_asset_ids: list[str] = Field(default_factory=list)
    include_locked_bibles: bool = Field(default=True)
    model: str | None = None
    confirm_generation: bool = Field(
        default=False,
        description="Bắt buộc xác nhận rõ trước khi gọi Image Generation API.",
    )


class VisualCandidateUpdateRequest(BaseModel):
    status: Literal["CANDIDATE", "SELECTED", "REJECTED"] | None = None
    is_favorite: bool | None = None
    attach_to_scene_id: str | None = None
    attach_to_bible_id: str | None = None


class VisualCandidateResponse(BaseModel):
    id: str
    project_id: str
    scene_id: str | None = None
    scene_title: str | None = None
    scene_code: str | None = None
    bible_id: str | None = None
    job_id: str | None = None
    asset_id: str
    asset_url: str
    width: int | None = None
    height: int | None = None
    mime_type: str
    size_bytes: int
    provider: str
    model: str
    prompt: str
    parameters_json: dict[str, Any] = Field(default_factory=dict)
    reference_asset_ids: list[str] = Field(default_factory=list)
    status: str
    is_favorite: bool
    created_at: datetime


class VisualGenerationBatchResponse(BaseModel):
    job_id: str
    provider: str
    model: str
    candidates: list[VisualCandidateResponse]
    usage: dict[str, Any] = Field(default_factory=dict)


class VisualApproveRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=1000)


class VisualWorkspaceResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    project_aspect_ratio: str
    provider_configured: bool
    provider_key: str
    provider_model: str
    pricing_notice: str
    scenes: list[SceneResponse] = Field(default_factory=list)
    bibles: list[ProjectBibleResponse] = Field(default_factory=list)
    reference_assets: list[VisualReferenceAssetResponse] = Field(default_factory=list)
    candidates: list[VisualCandidateResponse] = Field(default_factory=list)
