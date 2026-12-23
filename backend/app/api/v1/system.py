from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import DashboardSummaryResponse, HealthResponse
from app.schemas.system import (
    AppSettingsPayload,
    AppSettingsResponse,
    GenerationJobResponse,
    ProviderConfigResponse,
    ProviderConfigUpdate,
    ProviderTestResponse,
    UsageLedgerResponse,
    UsageSummaryResponse,
)
from app.services import system_service

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["System"])
def api_health(db: Session = Depends(get_db)) -> HealthResponse:
    return system_service.get_health_status(db)


@router.get("/dashboard", response_model=DashboardSummaryResponse, tags=["System"])
def api_dashboard(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    return system_service.get_dashboard_summary(db)


@router.get("/providers", response_model=list[ProviderConfigResponse], tags=["Providers"])
def api_list_providers(db: Session = Depends(get_db)) -> list[ProviderConfigResponse]:
    return system_service.list_provider_configs(db)


@router.patch("/providers/{provider_key}", response_model=ProviderConfigResponse, tags=["Providers"])
def api_update_provider(
    provider_key: str,
    payload: ProviderConfigUpdate,
    db: Session = Depends(get_db),
) -> ProviderConfigResponse:
    updated = system_service.update_provider_config(db, provider_key, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhà cung cấp AI yêu cầu.")
    return updated


@router.post("/providers/{provider_key}/test", response_model=ProviderTestResponse, tags=["Providers"])
def api_test_provider(
    provider_key: str,
    db: Session = Depends(get_db),
) -> ProviderTestResponse:
    result = system_service.test_provider_connection(db, provider_key)
    if not result:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhà cung cấp AI yêu cầu.")
    return result


@router.get("/jobs", response_model=list[GenerationJobResponse], tags=["Jobs"])
def api_list_jobs(
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[GenerationJobResponse]:
    jobs = system_service.list_jobs(db, status=status, limit=limit)
    return [GenerationJobResponse.model_validate(j) for j in jobs]


@router.get("/jobs/{job_id}", response_model=GenerationJobResponse, tags=["Jobs"])
def api_get_job(job_id: str, db: Session = Depends(get_db)) -> GenerationJobResponse:
    jobs = system_service.list_jobs(db, limit=200)
    match = next((j for j in jobs if j.id == job_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ yêu cầu.")
    return GenerationJobResponse.model_validate(match)


@router.post("/jobs/{job_id}/cancel", response_model=GenerationJobResponse, tags=["Jobs"])
def api_cancel_job(job_id: str, db: Session = Depends(get_db)) -> GenerationJobResponse:
    job = system_service.cancel_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ yêu cầu.")
    return GenerationJobResponse.model_validate(job)


@router.post("/jobs/{job_id}/retry", response_model=GenerationJobResponse, tags=["Jobs"])
def api_retry_job(job_id: str, db: Session = Depends(get_db)) -> GenerationJobResponse:
    try:
        job = system_service.retry_job(db, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ yêu cầu.")
    return GenerationJobResponse.model_validate(job)


@router.get("/usage/summary", response_model=UsageSummaryResponse, tags=["Usage"])
def api_usage_summary(db: Session = Depends(get_db)) -> UsageSummaryResponse:
    return system_service.get_usage_summary(db)


@router.get("/usage/ledger", response_model=list[UsageLedgerResponse], tags=["Usage"])
def api_usage_ledger(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[UsageLedgerResponse]:
    return system_service.list_usage_ledger(db, limit=limit)


@router.get("/settings", response_model=AppSettingsResponse, tags=["Settings"])
def api_get_settings(db: Session = Depends(get_db)) -> AppSettingsResponse:
    return system_service.get_app_settings_response(db)


@router.patch("/settings", response_model=AppSettingsResponse, tags=["Settings"])
def api_update_settings(
    payload: AppSettingsPayload,
    db: Session = Depends(get_db),
) -> AppSettingsResponse:
    system_service.save_app_settings_payload(db, payload)
    return system_service.get_app_settings_response(db)
