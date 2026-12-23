from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


# ---------- Structured Pydantic outputs for Gemini API ----------


class StructuredContentBrief(BaseModel):
    summary: str = Field(description="Tóm tắt ngắn gọn nội dung và mục tiêu của video.")
    main_message: str = Field(description="Thông điệp cốt lõi người xem cần nhớ sau khi xem.")
    target_audience_fit: str = Field(description="Vì sao cách tiếp cận này phù hợp với đối tượng mục tiêu.")
    hook: str = Field(description="Câu mở đầu (Hook) mạnh trong 5-15 giây đầu tiên.")
    outline: list[str] = Field(description="Danh sách các ý chính theo trình tự dàn ý.")
    cta: str = Field(description="Lời kêu gọi hành động (CTA) tự nhiên ở cuối video.")
    key_takeaways: list[str] = Field(description="3-5 điểm đúc kết ngắn gọn cho người xem.")


class StructuredNarrationSection(BaseModel):
    section_id: str = Field(description="Mã ngắn duy nhất, ví dụ: sec-01, sec-02.")
    label: str = Field(description="Nhãn phân đoạn, ví dụ: MỞ ĐẦU (HOOK), NGUYÊN LÝ CỐT LÕI, ỨNG DỤNG THỰC TẾ, KẾT LUẬN & CTA.")
    section_type: Literal["HOOK", "CONTEXT", "CORE", "EXAMPLE", "APPLICATION", "CTA", "OTHER"] = Field(
        default="CORE",
        description="Loại vai trò của phân đoạn trong kịch bản.",
    )
    time_range: str = Field(description="Ước lượng mốc thời gian, ví dụ: 00:00 – 00:45.")
    narration_text: str = Field(description="Lời dẫn chi tiết, tự nhiên, sẵn sàng để đọc voiceover.")
    visual_suggestion: str = Field(description="Gợi ý hình ảnh, B-roll, đồ họa minh họa cho phân đoạn.")


class FactCheckWarningItem(BaseModel):
    claim: str = Field(description="Nhận định, con số, mốc thời gian hoặc thông tin chuyên môn cần người dùng kiểm chứng.")
    reason: str = Field(description="Lý do cần kiểm tra lại (ví dụ: không có nguồn web trực tiếp, số liệu có thể thay đổi theo thời gian).")
    verification_status: Literal["NEEDS_VERIFICATION", "INFERRED", "OPINION", "USER_SOURCE_BASED"] = Field(
        default="NEEDS_VERIFICATION",
        description="Trạng thái phân loại nguồn gốc thông tin.",
    )
    suggested_check: str = Field(description="Gợi ý cách hoặc loại tài liệu chính thống để người dùng đối chiếu.")


class ReferencedSourceNote(BaseModel):
    title: str = Field(description="Tên nguồn tham khảo từ danh sách người dùng cung cấp hoặc ghi chú kiến thức nền.")
    source_kind: Literal["USER_PROVIDED", "MODEL_GENERAL_KNOWLEDGE"] = Field(
        default="MODEL_GENERAL_KNOWLEDGE",
        description="Phân biệt rõ nguồn người dùng cung cấp với kiến thức tổng quát của mô hình.",
    )
    note: str = Field(description="Cách nguồn này được sử dụng trong kịch bản; tuyệt đối không tự bịa URL.")


class StructuredKnowledgeScriptOutput(BaseModel):
    suggested_title: str = Field(description="Tiêu đề đề xuất hấp dẫn nhưng trung thực với nội dung.")
    content_brief: StructuredContentBrief
    narration_sections: list[StructuredNarrationSection] = Field(min_length=2)
    research_notes: list[ReferencedSourceNote] = Field(default_factory=list)
    fact_check_warnings: list[FactCheckWarningItem] = Field(default_factory=list)
    grounding_limitation_note: str = Field(
        description="Ghi chú minh bạch về giới hạn nguồn dữ liệu (ví dụ: chưa bật tìm kiếm web trực tiếp nên các số liệu cần người dùng xác minh)."
    )


class SectionRewriteOutput(BaseModel):
    label: str = Field(description="Nhãn phân đoạn sau khi biên tập.")
    time_range: str = Field(description="Mốc thời gian ước lượng.")
    narration_text: str = Field(description="Lời dẫn mới đã biên tập theo yêu cầu.")
    visual_suggestion: str = Field(description="Gợi ý hình ảnh minh họa cập nhật.")
    change_note: str = Field(description="Tóm tắt ngắn những điểm đã cải thiện.")


# ---------- API Request & Response Schemas ----------


class GenerateScriptRequest(BaseModel):
    custom_instruction: str | None = Field(default=None, max_length=2000)
    model_override: str | None = Field(default=None, max_length=128)


class ScriptSectionPayload(BaseModel):
    section_id: str = Field(..., min_length=1, max_length=64)
    label: str = Field(..., min_length=1, max_length=160)
    section_type: str = Field(default="CORE", max_length=32)
    time_range: str = Field(default="00:00 – 00:30", max_length=64)
    narration_text: str = Field(default="")
    visual_suggestion: str = Field(default="")


class ScriptUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    content_brief: dict[str, Any] | None = None
    sections: list[ScriptSectionPayload] = Field(default_factory=list)
    fact_check_warnings: list[dict[str, Any]] | None = None
    change_summary: str | None = Field(default=None, max_length=255)
    create_new_version: bool = Field(default=False)


class CreateVersionRequest(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    content_brief: dict[str, Any] | None = None
    sections: list[ScriptSectionPayload] | None = None
    fact_check_warnings: list[dict[str, Any]] | None = None
    change_summary: str = Field(default="Lưu phiên bản thủ công", max_length=255)


class RewriteSectionRequest(BaseModel):
    section_id: str | None = Field(default=None, max_length=64)
    action: Literal["REWRITE", "REGENERATE_HOOK", "REGENERATE_ENDING", "SHORTEN", "EXPAND"] = Field(
        default="REWRITE"
    )
    instruction: str | None = Field(default=None, max_length=2000)
    model_override: str | None = Field(default=None, max_length=128)


class ApproveScriptRequest(BaseModel):
    user_note: str | None = Field(default=None, max_length=2000)


class ScriptVersionResponse(APIModel):
    id: str
    script_id: str
    version_no: int
    title: str
    content_brief_json: dict[str, Any]
    structured_sections_json: list[dict[str, Any]]
    full_text: str
    fact_check_warnings_json: list[dict[str, Any]]
    generation_metadata_json: dict[str, Any]
    change_summary: str | None = None
    created_at: datetime
    word_count: int = 0


class ScriptResponse(APIModel):
    id: str
    project_id: str
    current_version_id: str | None = None
    approval_status: str
    updated_at: datetime
    current_version: ScriptVersionResponse | None = None
    versions: list[ScriptVersionResponse] = Field(default_factory=list)


class GenerateScriptResponse(BaseModel):
    script: ScriptResponse
    job_id: str
    provider: str
    model: str
    usage: dict[str, Any] | None = None
    project_status: str


class RewriteSectionResponse(BaseModel):
    script: ScriptResponse
    updated_section_id: str
    change_note: str
    job_id: str
    provider: str
    model: str
    usage: dict[str, Any] | None = None
