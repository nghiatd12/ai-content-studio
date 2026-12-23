from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import APIModel

# Canonical Vietnamese localized categories (slug -> Vietnamese label)
KNOWLEDGE_CATEGORIES: dict[str, str] = {
    "cinematic-daily-vlog": "Vlog điện ảnh đời thường",
    "ai-film": "Phim AI",
    "documentary": "Phim tài liệu",
    "storytelling": "Kể chuyện",
    "educational-videos": "Video giáo dục",
    "fast-paced-editing": "Dựng nhịp nhanh",
    "minimalist-videos": "Video tối giản",
    "emotional-storytelling": "Kể chuyện cảm xúc",
    "camera-movement": "Chuyển động máy quay",
    "color-grading": "Chỉnh màu",
    "sound-design": "Thiết kế âm thanh",
}

INSIGHT_CATEGORY_TO_KB_SLUG: dict[str, str] = {
    "HOOK": "storytelling",
    "STORYTELLING": "storytelling",
    "CAMERA": "camera-movement",
    "VISUAL_LIGHTING": "documentary",
    "COLOR_GRADING": "color-grading",
    "EDITING": "fast-paced-editing",
    "AUDIO": "sound-design",
    "SUBTITLES": "educational-videos",
    "OVERALL_STYLE": "cinematic-daily-vlog",
}


class TechniqueCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    category: str = Field(default="storytelling", max_length=64)
    explanation: str = Field(default="", max_length=8000)
    when_to_use: str = Field(default="", max_length=4000)
    do_notes: str = Field(default="", max_length=4000)
    dont_notes: str = Field(default="", max_length=4000)
    camera_technique: str = Field(default="", max_length=2000)
    shot_composition: str = Field(default="", max_length=2000)
    camera_movement: str = Field(default="", max_length=2000)
    lighting: str = Field(default="", max_length=2000)
    color_grading: str = Field(default="", max_length=2000)
    editing_rhythm: str = Field(default="", max_length=2000)
    transition_technique: str = Field(default="", max_length=2000)
    storytelling_pattern: str = Field(default="", max_length=2000)
    audio_pattern: str = Field(default="", max_length=2000)
    subtitle_treatment: str = Field(default="", max_length=2000)
    prompt_fragment: str = Field(default="", max_length=4000)
    tags: list[str] = Field(default_factory=list)
    user_notes: str = Field(default="", max_length=4000)
    user_rating: int = Field(default=0, ge=0, le=5)
    source_reference_video_id: str | None = None
    source_analysis_id: str | None = None
    source_insight_id: str | None = None
    evidence_start_ms: int | None = Field(default=None, ge=0)
    evidence_end_ms: int | None = Field(default=None, ge=0)
    evidence_keyframe_id: str | None = None
    collection_id: str | None = None


class TechniqueUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=64)
    explanation: str | None = Field(default=None, max_length=8000)
    when_to_use: str | None = Field(default=None, max_length=4000)
    do_notes: str | None = Field(default=None, max_length=4000)
    dont_notes: str | None = Field(default=None, max_length=4000)
    camera_technique: str | None = Field(default=None, max_length=2000)
    shot_composition: str | None = Field(default=None, max_length=2000)
    camera_movement: str | None = Field(default=None, max_length=2000)
    lighting: str | None = Field(default=None, max_length=2000)
    color_grading: str | None = Field(default=None, max_length=2000)
    editing_rhythm: str | None = Field(default=None, max_length=2000)
    transition_technique: str | None = Field(default=None, max_length=2000)
    storytelling_pattern: str | None = Field(default=None, max_length=2000)
    audio_pattern: str | None = Field(default=None, max_length=2000)
    subtitle_treatment: str | None = Field(default=None, max_length=2000)
    prompt_fragment: str | None = Field(default=None, max_length=4000)
    tags: list[str] | None = None
    user_notes: str | None = Field(default=None, max_length=4000)
    user_rating: int | None = Field(default=None, ge=0, le=5)
    is_archived: bool | None = None


class TechniqueMergeRequest(BaseModel):
    source_technique_ids: list[str] = Field(..., min_length=2)
    merged_name: str = Field(..., min_length=1, max_length=255)
    category: str | None = None
    archive_originals: bool = Field(default=True)


class TechniqueSplitPart(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    category: str | None = None
    explanation: str = Field(default="")
    prompt_fragment: str = Field(default="")
    tags: list[str] = Field(default_factory=list)


class TechniqueSplitRequest(BaseModel):
    parts: list[TechniqueSplitPart] = Field(..., min_length=2, max_length=6)
    archive_original: bool = Field(default=True)


class StyleCollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    summary: str = Field(default="", max_length=6000)
    category: str = Field(default="storytelling", max_length=64)
    tags: list[str] = Field(default_factory=list)
    user_notes: str = Field(default="", max_length=4000)
    user_rating: int = Field(default=0, ge=0, le=5)
    technique_ids: list[str] = Field(default_factory=list)
    reference_video_ids: list[str] = Field(default_factory=list)


class StyleCollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    summary: str | None = Field(default=None, max_length=6000)
    category: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None
    user_notes: str | None = Field(default=None, max_length=4000)
    user_rating: int | None = Field(default=None, ge=0, le=5)
    is_archived: bool | None = None


class AttachTechniqueRequest(BaseModel):
    technique_id: str
    priority: int = Field(default=1, ge=1, le=10)
    usage_notes: str = Field(default="", max_length=2000)


class AttachStyleSourceRequest(BaseModel):
    reference_video_id: str
    source_role: str = Field(default="Tham khảo chính", max_length=120)
    notes: str = Field(default="", max_length=2000)


class SaveInsightsToKnowledgeRequest(BaseModel):
    reference_video_id: str
    insight_ids: list[str] = Field(..., min_length=1)
    collection_id: str | None = None
    new_collection_name: str | None = Field(default=None, max_length=255)
    new_collection_category: str = Field(default="storytelling", max_length=64)
    new_collection_summary: str | None = Field(default=None, max_length=4000)


class CompareKnowledgeRequest(BaseModel):
    style_ids: list[str] = Field(default_factory=list)
    technique_ids: list[str] = Field(default_factory=list)


class CreativeTechniqueResponse(APIModel):
    id: str
    name: str
    category: str
    category_label: str = ""
    explanation: str
    when_to_use: str
    do_notes: str
    dont_notes: str
    camera_technique: str
    shot_composition: str
    camera_movement: str
    lighting: str
    color_grading: str
    editing_rhythm: str
    transition_technique: str
    storytelling_pattern: str
    audio_pattern: str
    subtitle_treatment: str
    prompt_fragment: str
    tags: list[str] = Field(default_factory=list)
    user_notes: str
    user_rating: int
    is_archived: bool
    source_reference_video_id: str | None = None
    source_video_title: str | None = None
    source_video_platform: str | None = None
    source_analysis_id: str | None = None
    source_insight_id: str | None = None
    evidence_start_ms: int | None = None
    evidence_end_ms: int | None = None
    evidence_keyframe_id: str | None = None
    evidence_keyframe_url: str | None = None
    provenance_json: dict[str, Any] = Field(default_factory=dict)
    collection_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StyleSourceResponse(APIModel):
    id: str
    reference_video_id: str
    title: str
    platform: str
    duration_ms: int | None = None
    thumbnail_url: str | None = None
    source_role: str
    notes: str
    created_at: datetime


class StyleCollectionListItem(APIModel):
    id: str
    name: str
    summary: str
    category: str
    category_label: str
    cover_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    user_notes: str
    user_rating: int
    usage_count: int
    is_archived: bool
    techniques_count: int = 0
    sources_count: int = 0
    created_at: datetime
    updated_at: datetime


class StyleCollectionDetailResponse(APIModel):
    id: str
    name: str
    summary: str
    category: str
    category_label: str
    cover_url: str | None = None
    tags: list[str] = Field(default_factory=list)
    user_notes: str
    user_rating: int
    usage_count: int
    is_archived: bool
    techniques: list[CreativeTechniqueResponse] = Field(default_factory=list)
    sources: list[StyleSourceResponse] = Field(default_factory=list)
    dna_sections: dict[str, list[str]] = Field(default_factory=dict)
    prompt_templates: list[dict[str, Any]] = Field(default_factory=list)
    example_scenes: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class KnowledgeSearchResponse(BaseModel):
    query: str
    engine: str = "SQLite FTS5"
    styles: list[StyleCollectionListItem] = Field(default_factory=list)
    techniques: list[CreativeTechniqueResponse] = Field(default_factory=list)
