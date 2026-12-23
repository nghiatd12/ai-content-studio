from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseModel):
    code: str
    message: str
    detail: str | None = None
    retryable: bool = False


class HealthProviderItem(BaseModel):
    provider_key: str
    display_name: str
    capability: str
    implementation_status: str
    configured: bool
    default_model: str | None = None


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    timestamp_utc: datetime
    database: dict[str, Any]
    storage: dict[str, Any]
    ffmpeg: dict[str, Any]
    worker: dict[str, Any]
    providers: list[HealthProviderItem]


class ActivityItem(BaseModel):
    id: str
    title: str
    subtitle: str
    category: str
    status: str
    timestamp_utc: datetime
    project_id: str | None = None


class DashboardSummaryResponse(BaseModel):
    profile_name: str
    profile_role: str
    total_projects: int
    knowledge_projects: int
    ai_film_projects: int
    approved_scripts: int
    active_jobs_count: int
    completed_jobs_count: int
    recent_projects: list[dict[str, Any]]
    active_jobs: list[dict[str, Any]]
    usage_this_month: dict[str, Any]
    recent_activities: list[ActivityItem]
    gemini_configured: bool
    gemini_model: str | None = None
    ffmpeg_available: bool
