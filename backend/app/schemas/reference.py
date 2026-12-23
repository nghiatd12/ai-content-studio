from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel

ConfidenceLabel = Literal["OBSERVED", "INFERRED", "UNKNOWN"]

DEFAULT_ANALYSIS_MODULES: dict[str, bool] = {
    "content": True,
    "editing": True,
    "visual": True,
    "audio": True,
    "storytelling": True,
    "camera": True,
    "overall_style": True,
}


# ---------- Structured Pydantic Output for Gemini Multimodal Video Analysis ----------


class AnalyzedTranscriptSegment(BaseModel):
    start_ms: int = Field(ge=0, description="Mốc bắt đầu (milliseconds).")
    end_ms: int = Field(ge=0, description="Mốc kết thúc (milliseconds).")
    text: str = Field(description="Nội dung lời nói hoặc chữ xuất hiện trong khoảng thời gian này.")
    speaker: str | None = Field(default=None, description="Nhãn người nói nếu nhận biết được (ví dụ: Người dẫn, Voiceover).")


class AnalyzedTimelineSegment(BaseModel):
    start_ms: int = Field(ge=0, description="Mốc bắt đầu phân đoạn tính bằng milliseconds.")
    end_ms: int = Field(ge=0, description="Mốc kết thúc phân đoạn tính bằng milliseconds.")
    title: str = Field(description="Tiêu đề ngắn mô tả diễn biến cảnh này.")
    segment_role: Literal["HOOK", "CONTEXT", "BODY", "B_ROLL", "CLIMAX", "CTA", "OTHER"] = Field(
        default="BODY",
        description="Vai trò của phân đoạn trong cấu trúc video.",
    )
    transcript_excerpt: str = Field(default="", description="Lời thoại/lời dẫn chính quan sát được trong đoạn.")
    visual_summary: str = Field(description="Mô tả bố cục, ánh sáng, chủ thể và màu sắc quan sát được.")
    camera_angle: str = Field(description="Góc máy quan sát được (ví dụ: Cận cảnh, Toàn cảnh, Góc thấp).")
    camera_movement: str = Field(description="Chuyển động máy quay (ví dụ: Tĩnh, Push-in chậm, Pan ngang, Handheld).")
    editing_technique: str = Field(description="Kỹ thuật dựng & chuyển cảnh (ví dụ: Hard cut, J-Cut, Match Cut, Zoom cut).")
    audio_notes: str = Field(description="Nhận xét về giọng đọc, nhạc nền, SFX, khoảng lặng (ghi rõ nếu không có âm thanh).")
    creative_lesson: str = Field(description="Bài học kỹ thuật có thể áp dụng cho video mới (không bịa số liệu retention/views).")
    confidence: ConfidenceLabel = Field(
        default="OBSERVED",
        description="OBSERVED nếu quan sát trực tiếp từ hình/tiếng, INFERRED nếu suy luận kỹ thuật, UNKNOWN nếu không đủ bằng chứng.",
    )


class AnalyzedInsightItem(BaseModel):
    category: Literal[
        "HOOK",
        "STORYTELLING",
        "CAMERA",
        "VISUAL_LIGHTING",
        "COLOR_GRADING",
        "EDITING",
        "AUDIO",
        "SUBTITLES",
        "OVERALL_STYLE",
    ] = Field(description="Nhóm kỹ thuật sáng tạo.")
    title: str = Field(description="Tên ngắn gọn của bài học/kỹ thuật sáng tạo.")
    finding: str = Field(description="Điều quan sát được cụ thể trong video tham khảo.")
    lesson: str = Field(description="Cách áp dụng nguyên tắc này vào nội dung nguyên bản mới.")
    insight_type: ConfidenceLabel = Field(default="OBSERVED")
    confidence_note: str = Field(description="Giải thích ngắn vì sao gán nhãn OBSERVED/INFERRED/UNKNOWN.")
    start_ms: int | None = Field(default=None, ge=0)
    end_ms: int | None = Field(default=None, ge=0)
    prompt_fragment: str = Field(
        default="",
        description="Đoạn mô tả kỹ thuật/phong cách ngắn gọn có thể tái sử dụng làm gợi ý prompt (không sao chép nội dung gốc).",
    )


class AnalyzedStyleDNA(BaseModel):
    effective_hook: str = Field(description="Đặc trưng Hook mở đầu.")
    storytelling_pattern: str = Field(description="Cấu trúc kể chuyện (ví dụ: Vấn đề -> Nguyên lý -> Ví dụ -> Kết mở).")
    visual_style: str = Field(description="Đặc trưng ánh sáng, bố cục và bảng màu.")
    editing_style: str = Field(description="Nhịp cắt trung bình, chuyển cảnh và cách dùng B-roll.")
    audio_signature: str = Field(description="Đặc trưng giọng dẫn, nhạc nền và SFX.")
    key_techniques: list[str] = Field(default_factory=list, description="Danh sách 3-6 tên kỹ thuật cốt lõi đáng học hỏi.")


class StructuredVideoAnalysisOutput(BaseModel):
    overview: str = Field(description="Tổng quan khách quan về nội dung, thể loại và cách thể hiện của video.")
    hook_analysis: str = Field(description="Phân tích chi tiết 3-15 giây đầu tiên.")
    story_structure: str = Field(description="Cấu trúc mạch kể chuyện từ đầu đến cuối.")
    visual_style_analysis: str = Field(description="Phân tích hình ảnh, ánh sáng, bố cục và chỉnh màu.")
    camera_analysis: str = Field(description="Phân tích cỡ cảnh, góc máy và chuyển động camera.")
    editing_rhythm_analysis: str = Field(description="Phân tích nhịp dựng, độ dài cảnh trung bình, chuyển cảnh.")
    audio_analysis: str = Field(description="Phân tích giọng đọc, nhạc nền, SFX, âm lượng (ghi rõ nếu video không có audio).")
    subtitles_analysis: str = Field(description="Phân tích phụ đề, text on-screen, kiểu chữ/vị trí nếu có.")
    cta_analysis: str = Field(description="Phân tích lời kêu gọi hành động / cách kết thúc video.")
    strengths: list[str] = Field(default_factory=list, description="Điểm mạnh quan sát được.")
    weaknesses: list[str] = Field(default_factory=list, description="Điểm yếu hoặc rủi ro cần tránh.")
    uncertainty_notes: list[str] = Field(
        default_factory=list,
        description="Những yếu tố không thể khẳng định chắc chắn từ video (ví dụ: không có dữ liệu retention/view thực tế, không biết thiết bị quay gốc).",
    )
    style_dna: AnalyzedStyleDNA
    overall_confidence: ConfidenceLabel = Field(default="OBSERVED")
    transcript_language: str = Field(default="vi")
    transcript_segments: list[AnalyzedTranscriptSegment] = Field(default_factory=list)
    timeline_segments: list[AnalyzedTimelineSegment] = Field(min_length=1)
    creative_insights: list[AnalyzedInsightItem] = Field(default_factory=list)


# ---------- API Request & Response Schemas ----------


class ReferenceUrlCreateRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2000)
    title: str | None = Field(default=None, max_length=255)
    rights_note: str | None = Field(default=None, max_length=1000)


class AnalyzeReferenceRequest(BaseModel):
    modules: dict[str, bool] | None = None
    model_override: str | None = Field(default=None, max_length=128)
    run_async: bool = Field(default=True)


class ManualTranscriptRequest(BaseModel):
    language: str = Field(default="vi", max_length=32)
    text: str = Field(..., min_length=1, max_length=100000)


class ApproveInsightsRequest(BaseModel):
    insight_ids: list[str] = Field(default_factory=list)
    deselect_others: bool = Field(default=True)


class AssetSummary(APIModel):
    id: str
    media_type: str
    relative_path: str
    original_filename: str | None = None
    mime_type: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None
    url: str = ""


class KeyframeResponse(APIModel):
    id: str
    reference_video_id: str
    timestamp_ms: int
    scene_score: float | None = None
    asset_id: str
    image_url: str = ""
    created_at: datetime


class TranscriptSegmentResponse(APIModel):
    id: str
    segment_index: int
    start_ms: int
    end_ms: int
    text: str
    speaker: str | None = None


class VideoTranscriptResponse(APIModel):
    id: str
    reference_video_id: str
    language: str
    full_text: str
    provider: str
    status: str
    segments: list[TranscriptSegmentResponse] = Field(default_factory=list)
    updated_at: datetime


class VideoAnalysisSegmentResponse(APIModel):
    id: str
    segment_index: int
    start_ms: int
    end_ms: int
    title: str
    segment_role: str
    transcript_excerpt: str
    visual_summary: str
    camera_angle: str
    camera_movement: str
    editing_technique: str
    audio_notes: str
    creative_lesson: str
    confidence: str
    keyframe_id: str | None = None
    keyframe_url: str | None = None
    evidence_json: dict[str, Any] = Field(default_factory=dict)


class CreativeInsightResponse(APIModel):
    id: str
    analysis_id: str
    reference_video_id: str
    category: str
    title: str
    finding: str
    lesson: str
    insight_type: str
    confidence_note: str | None = None
    start_ms: int | None = None
    end_ms: int | None = None
    keyframe_id: str | None = None
    keyframe_url: str | None = None
    prompt_fragment: str | None = None
    selected_for_kb: bool
    approved_at: datetime | None = None
    created_at: datetime


class VideoAnalysisResponse(APIModel):
    id: str
    reference_video_id: str
    job_id: str | None = None
    provider: str
    model: str
    analysis_version: int
    enabled_modules_json: dict[str, bool]
    report_json: dict[str, Any]
    overall_confidence_label: str
    status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    segments: list[VideoAnalysisSegmentResponse] = Field(default_factory=list)
    insights: list[CreativeInsightResponse] = Field(default_factory=list)


class ReferenceVideoListItem(APIModel):
    id: str
    platform: str
    source_url: str | None = None
    title: str
    creator_name: str | None = None
    ingest_status: str
    duration_ms: int | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    has_local_media: bool = False
    thumbnail_url: str | None = None
    keyframes_count: int = 0
    insights_count: int = 0
    selected_insights_count: int = 0
    latest_analysis_id: str | None = None
    latest_job_status: str | None = None
    latest_job_progress: int | None = None
    created_at: datetime
    updated_at: datetime


class ReferenceVideoDetailResponse(APIModel):
    id: str
    platform: str
    source_url: str | None = None
    external_id: str | None = None
    title: str
    creator_name: str | None = None
    description: str | None = None
    embed_html: str | None = None
    thumbnail_url: str | None = None
    media_url: str | None = None
    audio_url: str | None = None
    has_local_media: bool = False
    duration_ms: int | None = None
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    has_audio: bool = False
    rights_note: str | None = None
    ingest_status: str
    analysis_modules_json: dict[str, bool] = Field(default_factory=dict)
    error_message: str | None = None
    keyframes: list[KeyframeResponse] = Field(default_factory=list)
    transcript: VideoTranscriptResponse | None = None
    latest_analysis: VideoAnalysisResponse | None = None
    latest_job: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
