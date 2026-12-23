from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


class ProviderConfigResponse(APIModel):
    id: str
    provider_key: str
    display_name: str
    capability: str
    implementation_status: str
    enabled: bool
    configured: bool = False
    masked_credential: str | None = None
    credential_env_var: str | None = None
    default_model: str | None = None
    region: str | None = None
    endpoint: str | None = None
    extra_config_json: dict[str, Any] = Field(default_factory=dict)
    last_test_status: str | None = None
    last_test_latency_ms: int | None = None
    last_test_message: str | None = None
    last_tested_at: datetime | None = None
    updated_at: datetime


class ProviderConfigUpdate(BaseModel):
    enabled: bool | None = None
    default_model: str | None = Field(default=None, max_length=128)
    region: str | None = Field(default=None, max_length=64)
    endpoint: str | None = Field(default=None, max_length=255)


class ProviderTestResponse(BaseModel):
    provider_key: str
    ok: bool
    status: str
    latency_ms: int | None = None
    message: str
    available_models: list[str] = Field(default_factory=list)
    tested_at: datetime


class JobEventResponse(APIModel):
    id: str
    job_id: str
    event_type: str
    message: str
    payload_json: dict[str, Any] | None = None
    created_at: datetime


class GenerationJobResponse(APIModel):
    id: str
    project_id: str | None = None
    job_type: str
    provider: str
    model: str | None = None
    input_json: dict[str, Any]
    output_json: dict[str, Any] | None = None
    status: str
    progress: int
    provider_task_id: str | None = None
    retry_count: int
    error_code: str | None = None
    error_message: str | None = None
    cost_estimate_usd: float | None = None
    actual_usage_json: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    events: list[JobEventResponse] = Field(default_factory=list)


class UsageLedgerResponse(APIModel):
    id: str
    job_id: str | None = None
    project_id: str | None = None
    project_title: str | None = None
    provider: str
    model: str
    capability: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    usage_units_json: dict[str, Any] | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None
    currency: str
    price_source: str
    billing_source: str = "API_BILLING"
    recorded_at: datetime


class UsageSummaryResponse(BaseModel):
    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
    total_estimated_cost_usd: float | None = None
    monthly_budget_usd: float | None = None
    budget_warning_percent: int = 80
    api_billing_requests: int = 0
    subscription_requests: int = 0
    external_paid_requests: int = 0
    by_billing_source: list[dict[str, Any]] = Field(default_factory=list)
    by_provider: list[dict[str, Any]]
    by_capability: list[dict[str, Any]]
    by_project: list[dict[str, Any]]
    pricing_note: str


class AppSettingsPayload(BaseModel):
    creator_name: str = Field(default="Người sáng tạo cục bộ", max_length=120)
    creator_role: str = Field(default="Studio cá nhân · Windows Local", max_length=120)
    workspace_name: str = Field(default="AI Content Studio — Cá nhân", max_length=160)
    ui_language: str = Field(default="vi", max_length=16)
    timezone: str = Field(default="Asia/Ho_Chi_Minh", max_length=64)
    default_platform: str = Field(default="YOUTUBE", max_length=32)
    default_aspect_ratio: str = Field(default="16:9", max_length=16)
    default_resolution: str = Field(default="1080p", max_length=32)
    default_fps: int = Field(default=30, ge=15, le=120)
    monthly_budget_usd: float | None = Field(default=None, ge=0)
    budget_warning_percent: int = Field(default=80, ge=10, le=100)
    max_takes_per_scene: int = Field(default=2, ge=1, le=5)
    max_retries: int = Field(default=2, ge=0, le=5)
    prefer_google_flow_subscription: bool = Field(default=True)
    enable_paid_video_api: bool = Field(default=False)


class AppSettingsResponse(BaseModel):
    settings: AppSettingsPayload
    runtime_info: dict[str, Any]
