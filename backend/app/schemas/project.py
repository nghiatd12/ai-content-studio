from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import (
    AudioMode,
    ContentMode,
    PlatformType,
    ProjectStatus,
    ProjectType,
    SourceType,
    VerificationStatus,
)
from app.schemas.common import APIModel


class CreativeBriefInput(BaseModel):
    topic: str = Field(default="", max_length=2000)
    category: str = Field(default="Công nghệ & Khoa học", max_length=120)
    target_audience: str = Field(default="Người xem phổ thông", max_length=255)
    tone: str = Field(default="Chuyên nghiệp, dễ hiểu", max_length=120)
    content_mode: ContentMode = Field(default=ContentMode.KNOWLEDGE_BASED)
    narration_style: str = Field(default="Kể chuyện trực quan", max_length=120)
    visual_style: str = Field(default="Tài liệu hiện đại", max_length=120)
    additional_instructions: str | None = Field(default=None, max_length=4000)


class CreativeBriefResponse(APIModel):
    id: str
    project_id: str
    topic: str
    category: str
    target_audience: str
    tone: str
    content_mode: str
    narration_style: str
    visual_style: str
    additional_instructions: str | None = None
    updated_at: datetime


class ResearchSourceCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    url: str | None = Field(default=None, max_length=2000)
    publisher: str | None = Field(default=None, max_length=255)
    excerpt: str | None = Field(default=None, max_length=8000)
    source_type: SourceType = Field(default=SourceType.USER_NOTE)
    verification_status: VerificationStatus = Field(default=VerificationStatus.VERIFIED)


class ResearchSourceResponse(APIModel):
    id: str
    project_id: str
    title: str
    url: str | None = None
    publisher: str | None = None
    excerpt: str | None = None
    source_type: str
    verification_status: str
    created_at: datetime


class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    project_type: ProjectType = Field(default=ProjectType.KNOWLEDGE)
    description: str | None = Field(default=None, max_length=4000)
    platform: PlatformType = Field(default=PlatformType.YOUTUBE)
    aspect_ratio: str = Field(default="16:9", max_length=16)
    target_duration_sec: int = Field(default=300, ge=15, le=7200)
    language: str = Field(default="vi", max_length=32)
    audio_mode: AudioMode = Field(default=AudioMode.NARRATION)
    brief: CreativeBriefInput | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    platform: PlatformType | None = None
    aspect_ratio: str | None = Field(default=None, max_length=16)
    target_duration_sec: int | None = Field(default=None, ge=15, le=7200)
    language: str | None = Field(default=None, max_length=32)
    audio_mode: AudioMode | None = None
    status: ProjectStatus | None = None
    brief: CreativeBriefInput | None = None


class ProjectListItem(APIModel):
    id: str
    title: str
    project_type: str
    status: str
    description: str | None = None
    platform: str
    aspect_ratio: str
    target_duration_sec: int
    language: str
    audio_mode: str = AudioMode.NARRATION.value
    created_at: datetime
    updated_at: datetime
    topic: str = ""
    category: str = ""
    content_mode: str = ContentMode.KNOWLEDGE_BASED.value
    script_approval_status: str = "DRAFT"
    script_versions_count: int = 0
    word_count: int = 0
    sections_count: int = 0


class ApprovalResponse(APIModel):
    id: str
    project_id: str
    target_type: str
    target_id: str
    state: str
    user_note: str | None = None
    created_at: datetime


class ProjectDetailResponse(APIModel):
    id: str
    title: str
    project_type: str
    status: str
    description: str | None = None
    platform: str
    aspect_ratio: str
    target_duration_sec: int
    language: str
    audio_mode: str = AudioMode.NARRATION.value
    created_at: datetime
    updated_at: datetime
    brief: CreativeBriefResponse | None = None
    sources: list[ResearchSourceResponse] = Field(default_factory=list)
    script_approval_status: str = "DRAFT"
    current_version_no: int | None = None
    approvals: list[ApprovalResponse] = Field(default_factory=list)
    recent_jobs: list[dict[str, Any]] = Field(default_factory=list)
