from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.enums import ContentMode, PlatformType
from app.schemas.common import APIModel
from app.schemas.script import (
    FactCheckWarningItem,
    ScriptResponse,
    StructuredContentBrief,
)

ApplicationMode = Literal["CAMERA", "EDITING", "VISUAL", "STORYTELLING", "AUDIO", "COMBINED"]

APPLICATION_MODE_LABELS: dict[str, str] = {
    "CAMERA": "Chỉ áp dụng cách quay & góc máy",
    "EDITING": "Áp dụng cách dựng & nhịp cắt",
    "VISUAL": "Áp dụng phong cách hình ảnh & ánh sáng",
    "STORYTELLING": "Áp dụng cấu trúc kể chuyện (Storytelling)",
    "AUDIO": "Áp dụng phong cách âm thanh & nhịp đọc",
    "COMBINED": "Kết hợp toàn bộ kỹ thuật đã chọn",
}


# ---------- Gemini Structured Output for M4 ----------


class AppliedNarrationSection(BaseModel):
    section_id: str = Field(description="Mã ngắn phân đoạn, ví dụ: sec-01, sec-02.")
    label: str = Field(description="Nhãn phân đoạn, ví dụ: MỞ ĐẦU (HOOK), NGUYÊN LÝ CỐT LÕI.")
    section_type: Literal["HOOK", "CONTEXT", "CORE", "EXAMPLE", "APPLICATION", "CTA", "OTHER"] = Field(
        default="CORE"
    )
    time_range: str = Field(description="Mốc thời gian ước lượng, ví dụ: 00:00 – 00:35.")
    narration_text: str = Field(
        description="Lời dẫn nguyên bản 100% cho chủ đề mới, tuyệt đối không sao chép lời thoại video nguồn."
    )
    visual_suggestion: str = Field(
        description="Gợi ý hình ảnh, góc máy, ánh sáng và nhịp dựng cho phân đoạn này."
    )
    applied_technique_notes: list[str] = Field(
        default_factory=list,
        description="Ghi rõ tên kỹ thuật từ Kho kiến thức đã được áp dụng ở phân đoạn này và cách áp dụng.",
    )


class StoryboardProposalScene(BaseModel):
    scene_no: int = Field(ge=1)
    title: str = Field(description="Tên ngắn của cảnh đề xuất.")
    section_id: str = Field(description="Mã phân đoạn kịch bản tương ứng (ví dụ: sec-01).")
    duration_sec: int = Field(ge=1, le=300)
    shot_type: str = Field(description="Cỡ cảnh đề xuất (Toàn cảnh, Trung cảnh, Cận cảnh, Macro...).")
    camera_movement: str = Field(description="Chuyển động máy quay đề xuất.")
    lighting_color: str = Field(description="Định hướng ánh sáng và bảng màu.")
    editing_note: str = Field(description="Ghi chú nhịp cắt/chuyển cảnh (ví dụ: J-Cut, Match Cut).")
    applied_techniques: list[str] = Field(
        default_factory=list,
        description="Danh sách tên kỹ thuật từ Kho kiến thức ảnh hưởng tới cảnh này.",
    )
    visual_prompt_idea: str = Field(
        description="Ý tưởng prompt hình ảnh nguyên bản phù hợp chủ đề mới (không sao chép nhân vật/cảnh gốc)."
    )


class TechniqueApplicationItem(BaseModel):
    technique_name: str = Field(description="Tên chính xác của kỹ thuật đã truy xuất từ Kho kiến thức.")
    source_knowledge_name: str = Field(
        default="",
        description="Tên bộ sưu tập hoặc video nguồn của kỹ thuật này (nếu có trong context).",
    )
    where_applied: str = Field(
        description="Kỹ thuật này được áp dụng ở phân đoạn / cảnh nào (ví dụ: sec-01 Mở đầu, Cảnh 1–2)."
    )
    how_applied: str = Field(
        description="Giải thích cụ thể cách chuyển hóa kỹ thuật vào chủ đề mới một cách nguyên bản."
    )


class StructuredKnowledgeAppliedOutput(BaseModel):
    suggested_title: str = Field(description="Tiêu đề mới hấp dẫn, nguyên bản cho chủ đề người dùng nhập.")
    content_brief: StructuredContentBrief
    narration_sections: list[AppliedNarrationSection] = Field(min_length=2)
    storyboard_proposals: list[StoryboardProposalScene] = Field(min_length=2)
    technique_applications: list[TechniqueApplicationItem] = Field(min_length=1)
    originality_statement: str = Field(
        description="Giải thích cách nội dung mới giữ tính nguyên bản và tránh sao chép video nguồn."
    )
    fact_check_warnings: list[FactCheckWarningItem] = Field(default_factory=list)
    grounding_limitation_note: str = Field(
        description="Ghi chú minh bạch về giới hạn tìm kiếm web trực tiếp (nếu có)."
    )


# ---------- API Request & Response Schemas ----------


class RetrievePreviewRequest(BaseModel):
    topic: str = Field(default="", max_length=2000)
    style_ids: list[str] = Field(default_factory=list)
    technique_ids: list[str] = Field(default_factory=list)
    application_mode: ApplicationMode = Field(default="COMBINED")
    include_fts_suggestions: bool = Field(default=True)
    max_techniques: int = Field(default=12, ge=1, le=24)


class RetrievedTechniqueContext(BaseModel):
    technique_id: str
    name: str
    category: str
    category_label: str
    explanation: str
    when_to_use: str
    do_notes: str
    dont_notes: str
    craft_summary: str
    prompt_fragment: str
    retrieval_source: Literal["USER_SELECTED_STYLE", "USER_SELECTED_TECHNIQUE", "FTS5_TOPIC_MATCH"]
    relevance_score: float
    style_ids: list[str] = Field(default_factory=list)
    style_names: list[str] = Field(default_factory=list)
    source_reference_video_id: str | None = None
    source_video_title: str | None = None
    evidence_start_ms: int | None = None
    evidence_end_ms: int | None = None


class RetrievePreviewResponse(BaseModel):
    application_mode: str
    application_mode_label: str
    selected_styles_count: int
    total_retrieved_techniques: int
    fts5_suggested_count: int
    source_videos_count: int
    techniques: list[RetrievedTechniqueContext] = Field(default_factory=list)


class ApplyKnowledgeToProjectRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    topic: str = Field(..., min_length=3, max_length=2000)
    category: str = Field(default="Công nghệ & Khoa học", max_length=120)
    target_audience: str = Field(default="Người xem phổ thông", max_length=255)
    platform: PlatformType = Field(default=PlatformType.YOUTUBE)
    aspect_ratio: str = Field(default="16:9", max_length=16)
    target_duration_sec: int = Field(default=240, ge=15, le=7200)
    language: str = Field(default="vi", max_length=32)
    tone: str = Field(default="Chuyên nghiệp, cuốn hút", max_length=120)
    content_mode: ContentMode = Field(default=ContentMode.KNOWLEDGE_BASED)
    narration_style: str = Field(default="Kể chuyện trực quan", max_length=120)
    additional_instructions: str | None = Field(default=None, max_length=4000)

    style_ids: list[str] = Field(default_factory=list)
    technique_ids: list[str] = Field(default_factory=list)
    application_mode: ApplicationMode = Field(default="COMBINED")
    include_fts_suggestions: bool = Field(default=True)
    originality_strictness: Literal["HIGH", "BALANCED"] = Field(default="HIGH")
    model_override: str | None = Field(default=None, max_length=128)


class ContentStyleApplicationResponse(APIModel):
    id: str
    project_id: str
    script_version_id: str | None = None
    collection_id: str | None = None
    technique_id: str | None = None
    application_mode: str
    technique_name: str
    style_name: str | None = None
    source_video_title: str | None = None
    applied_to_section: str
    how_applied: str
    evidence_timestamp_ms: int | None = None
    created_at: datetime


class OriginalityCheckResult(BaseModel):
    strictness: str
    checked_source_transcripts: int
    max_source_overlap_percent: float
    passed: bool
    warnings: list[str] = Field(default_factory=list)
    summary: str


class ApplyKnowledgeToProjectResponse(BaseModel):
    project_id: str
    project_title: str
    project_status: str
    application_mode: str
    application_mode_label: str
    script: ScriptResponse
    storyboard_proposals: list[dict[str, Any]] = Field(default_factory=list)
    applications: list[ContentStyleApplicationResponse] = Field(default_factory=list)
    retrieved_techniques: list[RetrievedTechniqueContext] = Field(default_factory=list)
    originality_check: OriginalityCheckResult
    originality_statement: str
    job_id: str
    provider: str
    model: str
    usage: dict[str, Any] | None = None
