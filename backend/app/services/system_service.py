from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.storage import detect_ffmpeg, ensure_storage_root, get_storage_usage_bytes
from app.models import (
    AppSetting,
    Approval,
    GenerationJob,
    JobEvent,
    JobStatus,
    Project,
    ProjectStatus,
    ProjectType,
    ProviderConfig,
    Script,
    UsageLedger,
)
from app.providers.gemini_image import GeminiImageProvider
from app.providers.gemini_text import GeminiTextProvider
from app.providers.gemini_tts import GeminiTTSProvider
from app.providers.google_veo import GoogleVeoVideoProvider, KlingVideoProvider
from app.providers.registry import (
    ensure_default_providers,
    resolve_provider_credential_status,
)
from app.schemas.common import ActivityItem, DashboardSummaryResponse, HealthProviderItem, HealthResponse
from app.schemas.system import (
    AppSettingsPayload,
    AppSettingsResponse,
    ProviderConfigResponse,
    ProviderConfigUpdate,
    ProviderTestResponse,
    UsageLedgerResponse,
    UsageSummaryResponse,
)

APP_SETTINGS_KEY = "studio_settings"
WORKER_HEARTBEAT_KEY = "worker_heartbeat"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_app_settings_payload(db: Session) -> AppSettingsPayload:
    row = db.query(AppSetting).filter(AppSetting.key == APP_SETTINGS_KEY).first()
    if not row or not isinstance(row.value_json, dict):
        return AppSettingsPayload()
    return AppSettingsPayload.model_validate(row.value_json)


def save_app_settings_payload(db: Session, payload: AppSettingsPayload) -> AppSettingsPayload:
    row = db.query(AppSetting).filter(AppSetting.key == APP_SETTINGS_KEY).first()
    data = payload.model_dump()
    if row is None:
        row = AppSetting(key=APP_SETTINGS_KEY, value_json=data)
        db.add(row)
    else:
        row.value_json = data
        row.updated_at = _utcnow()
    db.commit()
    return payload


def get_app_settings_response(db: Session) -> AppSettingsResponse:
    settings = get_settings()
    storage_root = ensure_storage_root()
    storage_bytes = get_storage_usage_bytes(storage_root)
    ffmpeg_info = detect_ffmpeg()
    return AppSettingsResponse(
        settings=get_app_settings_payload(db),
        runtime_info={
            "app_version": settings.app_version,
            "database_url_redacted": "SQLite (local)",
            "storage_root": str(storage_root),
            "storage_used_bytes": storage_bytes,
            "ffmpeg": ffmpeg_info,
            "gemini_configured": bool(settings.get_env_secret("GEMINI_API_KEY")),
            "env_file_hint": ".env (ở thư mục gốc dự án — chỉ backend đọc, không gửi lên frontend)",
        },
    )


def get_worker_status(db: Session) -> dict[str, Any]:
    row = db.query(AppSetting).filter(AppSetting.key == WORKER_HEARTBEAT_KEY).first()
    queued_count = (
        db.query(GenerationJob)
        .filter(GenerationJob.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value, JobStatus.WAITING_PROVIDER.value]))
        .count()
    )
    if not row or not isinstance(row.value_json, dict) or not row.value_json.get("last_seen_utc"):
        return {
            "online": False,
            "status": "STOPPED",
            "last_seen_utc": None,
            "active_or_queued_jobs": queued_count,
        }
    try:
        last_seen = datetime.fromisoformat(str(row.value_json["last_seen_utc"]))
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        online = (_utcnow() - last_seen) <= timedelta(seconds=15)
    except ValueError:
        last_seen = None
        online = False

    return {
        "online": online,
        "status": "ONLINE" if online else "STALE",
        "last_seen_utc": last_seen.isoformat() if last_seen else None,
        "pid": row.value_json.get("pid"),
        "active_or_queued_jobs": queued_count,
    }


def list_provider_configs(db: Session) -> list[ProviderConfigResponse]:
    rows = ensure_default_providers(db)
    results: list[ProviderConfigResponse] = []
    for row in rows:
        configured, masked = resolve_provider_credential_status(row)
        results.append(
            ProviderConfigResponse(
                id=row.id,
                provider_key=row.provider_key,
                display_name=row.display_name,
                capability=row.capability,
                implementation_status=row.implementation_status,
                enabled=row.enabled,
                configured=configured,
                masked_credential=masked,
                credential_env_var=row.credential_env_var,
                default_model=row.default_model,
                region=row.region,
                endpoint=row.endpoint,
                extra_config_json=row.extra_config_json or {},
                last_test_status=row.last_test_status,
                last_test_latency_ms=row.last_test_latency_ms,
                last_test_message=row.last_test_message,
                last_tested_at=row.last_tested_at,
                updated_at=row.updated_at,
            )
        )
    return results


def update_provider_config(
    db: Session, provider_key: str, payload: ProviderConfigUpdate
) -> ProviderConfigResponse | None:
    ensure_default_providers(db)
    row = db.query(ProviderConfig).filter(ProviderConfig.provider_key == provider_key).first()
    if not row:
        return None
    if payload.enabled is not None:
        row.enabled = payload.enabled
    if payload.default_model is not None:
        row.default_model = payload.default_model.strip() or None
    if payload.region is not None:
        row.region = payload.region.strip() or None
    if payload.endpoint is not None:
        row.endpoint = payload.endpoint.strip() or None
    row.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    configured, masked = resolve_provider_credential_status(row)
    return ProviderConfigResponse(
        id=row.id,
        provider_key=row.provider_key,
        display_name=row.display_name,
        capability=row.capability,
        implementation_status=row.implementation_status,
        enabled=row.enabled,
        configured=configured,
        masked_credential=masked,
        credential_env_var=row.credential_env_var,
        default_model=row.default_model,
        region=row.region,
        endpoint=row.endpoint,
        extra_config_json=row.extra_config_json or {},
        last_test_status=row.last_test_status,
        last_test_latency_ms=row.last_test_latency_ms,
        last_test_message=row.last_test_message,
        last_tested_at=row.last_tested_at,
        updated_at=row.updated_at,
    )


def test_provider_connection(db: Session, provider_key: str) -> ProviderTestResponse | None:
    ensure_default_providers(db)
    row = db.query(ProviderConfig).filter(ProviderConfig.provider_key == provider_key).first()
    if not row:
        return None

    now = _utcnow()
    if provider_key in ("gemini_text", "gemini_video_analysis"):
        provider = GeminiTextProvider(default_model=row.default_model)
        res = provider.test_connection(model=row.default_model)
        row.last_test_status = res.status
        row.last_test_latency_ms = res.latency_ms
        row.last_test_message = res.message
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=res.ok,
            status=res.status,
            latency_ms=res.latency_ms,
            message=res.message,
            available_models=res.available_models,
            tested_at=now,
        )

    if provider_key == "gemini_image":
        img_provider = GeminiImageProvider(default_model=row.default_model)
        res = img_provider.test_connection(model=row.default_model)
        row.last_test_status = res.status
        row.last_test_latency_ms = res.latency_ms
        row.last_test_message = res.message
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=res.ok,
            status=res.status,
            latency_ms=res.latency_ms,
            message=res.message,
            available_models=res.available_models,
            tested_at=now,
        )

    if provider_key == "google_veo":
        veo_provider = GoogleVeoVideoProvider(default_model=row.default_model)
        res = veo_provider.test_connection(model=row.default_model)
        row.last_test_status = res.status
        row.last_test_latency_ms = res.latency_ms
        row.last_test_message = res.message
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=res.ok,
            status=res.status,
            latency_ms=res.latency_ms,
            message=res.message,
            available_models=res.available_models,
            tested_at=now,
        )

    if provider_key == "vietnamese_tts":
        tts_provider = GeminiTTSProvider(default_model=row.default_model)
        res = tts_provider.test_connection(model=row.default_model)
        row.last_test_status = res.status
        row.last_test_latency_ms = res.latency_ms
        row.last_test_message = res.message
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=res.ok,
            status=res.status,
            latency_ms=res.latency_ms,
            message=res.message,
            available_models=res.available_models,
            tested_at=now,
        )

    if provider_key == "google_flow_handoff":
        msg = "Quy trình Google Flow Handoff / Import thủ công đã sẵn sàng (xuất gói prompt + ảnh, nhập lại MP4 cục bộ)."
        row.last_test_status = "READY"
        row.last_test_latency_ms = 0
        row.last_test_message = msg
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=True,
            status="READY",
            latency_ms=0,
            message=msg,
            available_models=["manual-handoff"],
            tested_at=now,
        )

    if provider_key == "kling_video":
        kling_provider = KlingVideoProvider()
        res = kling_provider.test_connection(model=row.default_model)
        row.last_test_status = res.status
        row.last_test_latency_ms = res.latency_ms
        row.last_test_message = res.message
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=res.ok,
            status=res.status,
            latency_ms=res.latency_ms,
            message=res.message,
            available_models=res.available_models,
            tested_at=now,
        )

    if provider_key == "ffmpeg_local":
        ffmpeg = detect_ffmpeg()
        ok = bool(ffmpeg["available"])
        status = "READY" if ok else "NOT_INSTALLED"
        msg = (
            f"Đã phát hiện FFmpeg tại {ffmpeg['ffmpeg_path']}"
            if ok
            else "Chưa phát hiện FFmpeg/FFprobe trong PATH. Cần cài đặt trước khi chạy M2/M7."
        )
        row.last_test_status = status
        row.last_test_latency_ms = 0
        row.last_test_message = msg
        row.last_tested_at = now
        db.commit()
        return ProviderTestResponse(
            provider_key=provider_key,
            ok=ok,
            status=status,
            latency_ms=0,
            message=msg,
            available_models=[],
            tested_at=now,
        )

    msg = f"Nhà cung cấp '{row.display_name}' chưa được triển khai ở milestone hiện tại ({row.extra_config_json.get('milestone', 'tương lai')})."
    row.last_test_status = "NOT_IMPLEMENTED"
    row.last_test_latency_ms = None
    row.last_test_message = msg
    row.last_tested_at = now
    db.commit()
    return ProviderTestResponse(
        provider_key=provider_key,
        ok=False,
        status="NOT_IMPLEMENTED",
        latency_ms=None,
        message=msg,
        available_models=[],
        tested_at=now,
    )


def get_health_status(db: Session) -> HealthResponse:
    settings = get_settings()
    db_ok = True
    db_detail = "SQLite WAL kết nối bình thường"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_ok = False
        db_detail = str(exc)

    storage_root = ensure_storage_root()
    storage_writable = storage_root.exists() and storage_root.is_dir()
    ffmpeg_info = detect_ffmpeg()
    worker_info = get_worker_status(db)
    providers = list_provider_configs(db)

    return HealthResponse(
        status="ok" if (db_ok and storage_writable) else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        timestamp_utc=_utcnow(),
        database={"ok": db_ok, "detail": db_detail},
        storage={
            "ok": storage_writable,
            "path": str(storage_root),
            "used_bytes": get_storage_usage_bytes(storage_root),
        },
        ffmpeg=ffmpeg_info,
        worker=worker_info,
        providers=[
            HealthProviderItem(
                provider_key=p.provider_key,
                display_name=p.display_name,
                capability=p.capability,
                implementation_status=p.implementation_status,
                configured=p.configured,
                default_model=p.default_model,
            )
            for p in providers
        ],
    )


def get_usage_summary(db: Session) -> UsageSummaryResponse:
    app_settings = get_app_settings_payload(db)
    rows = db.query(UsageLedger).order_by(UsageLedger.recorded_at.desc()).all()
    project_titles = {
        p.id: p.title for p in db.query(Project.id, Project.title).all()
    }

    total_in = 0
    total_out = 0
    total_tok = 0
    cost_values: list[float] = []

    by_provider: dict[str, dict[str, Any]] = {}
    by_cap: dict[str, dict[str, Any]] = {}
    by_proj: dict[str, dict[str, Any]] = {}
    by_billing: dict[str, dict[str, Any]] = {
        "SUBSCRIPTION_CREDITS": {
            "billing_source": "SUBSCRIPTION_CREDITS",
            "label": "Gói đăng ký (Google AI Pro Subscription)",
            "requests": 0,
            "total_tokens": 0,
            "api_cost_usd": 0.0,
            "note": "Video/ảnh tạo thủ công trên Google Flow bằng credit gói Pro — không tính phí API.",
        },
        "API_BILLING": {
            "billing_source": "API_BILLING",
            "label": "API Billing (Pay-as-you-go)",
            "requests": 0,
            "total_tokens": 0,
            "api_cost_usd": None,
            "note": "Các lượt gọi trực tiếp qua API Key (Gemini Text, TTS, Image, Veo API).",
        },
        "EXTERNAL_PAID_CREDITS": {
            "billing_source": "EXTERNAL_PAID_CREDITS",
            "label": "External Paid Credits (Kling / Bên thứ ba)",
            "requests": 0,
            "total_tokens": 0,
            "api_cost_usd": None,
            "note": "Credit trả phí tại nền tảng ngoài (tách biệt với API billing Google).",
        },
    }

    for r in rows:
        in_t = r.input_tokens or 0
        out_t = r.output_tokens or 0
        tot_t = r.total_tokens if r.total_tokens is not None else (in_t + out_t)
        total_in += in_t
        total_out += out_t
        total_tok += tot_t
        bsource = str(getattr(r, "billing_source", None) or "API_BILLING")
        if bsource not in by_billing:
            bsource = "API_BILLING"
        by_billing[bsource]["requests"] += 1
        by_billing[bsource]["total_tokens"] += tot_t

        # Subscription credits NEVER count toward API billing cost totals!
        if bsource == "API_BILLING":
            if r.actual_cost_usd is not None:
                cost_values.append(r.actual_cost_usd)
            elif r.estimated_cost_usd is not None:
                cost_values.append(r.estimated_cost_usd)

        p_entry = by_provider.setdefault(
            r.provider, {"provider": r.provider, "requests": 0, "total_tokens": 0, "estimated_cost_usd": None}
        )
        p_entry["requests"] += 1
        p_entry["total_tokens"] += tot_t

        c_entry = by_cap.setdefault(
            r.capability, {"capability": r.capability, "requests": 0, "total_tokens": 0, "estimated_cost_usd": None}
        )
        c_entry["requests"] += 1
        c_entry["total_tokens"] += tot_t

        proj_key = r.project_id or "unassigned"
        proj_entry = by_proj.setdefault(
            proj_key,
            {
                "project_id": r.project_id,
                "project_title": project_titles.get(r.project_id, "Không gắn dự án") if r.project_id else "Không gắn dự án",
                "requests": 0,
                "total_tokens": 0,
                "estimated_cost_usd": None,
            },
        )
        proj_entry["requests"] += 1
        proj_entry["total_tokens"] += tot_t

    return UsageSummaryResponse(
        total_requests=len(rows),
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_tokens=total_tok,
        total_estimated_cost_usd=round(sum(cost_values), 6) if cost_values else None,
        monthly_budget_usd=app_settings.monthly_budget_usd,
        budget_warning_percent=app_settings.budget_warning_percent,
        api_billing_requests=by_billing["API_BILLING"]["requests"],
        subscription_requests=by_billing["SUBSCRIPTION_CREDITS"]["requests"],
        external_paid_requests=by_billing["EXTERNAL_PAID_CREDITS"]["requests"],
        by_billing_source=list(by_billing.values()),
        by_provider=list(by_provider.values()),
        by_capability=list(by_cap.values()),
        by_project=sorted(by_proj.values(), key=lambda x: x["total_tokens"], reverse=True),
        pricing_note=(
            "Hệ thống tách biệt hoàn toàn 3 nguồn chi phí: Gói đăng ký Google AI Pro (Google Flow — 0 USD phí API), "
            "API Billing (token thực tế từ Gemini API), và External Paid Credits. "
            "Không bao giờ cộng tác vụ Google Flow thủ công vào chi phí API."
        ),
    )


def list_usage_ledger(db: Session, limit: int = 100) -> list[UsageLedgerResponse]:
    rows = db.query(UsageLedger).order_by(UsageLedger.recorded_at.desc()).limit(limit).all()
    project_titles = {p.id: p.title for p in db.query(Project.id, Project.title).all()}
    return [
        UsageLedgerResponse(
            id=r.id,
            job_id=r.job_id,
            project_id=r.project_id,
            project_title=project_titles.get(r.project_id) if r.project_id else None,
            provider=r.provider,
            model=r.model,
            capability=r.capability,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            total_tokens=r.total_tokens,
            usage_units_json=r.usage_units_json,
            estimated_cost_usd=r.estimated_cost_usd,
            actual_cost_usd=r.actual_cost_usd,
            currency=r.currency,
            price_source=r.price_source,
            billing_source=str(getattr(r, "billing_source", None) or "API_BILLING"),
            recorded_at=r.recorded_at,
        )
        for r in rows
    ]


def list_jobs(db: Session, status: str | None = None, limit: int = 50) -> list[GenerationJob]:
    query = db.query(GenerationJob).options(selectinload(GenerationJob.events))
    if status:
        query = query.filter(GenerationJob.status == status)
    return query.order_by(GenerationJob.created_at.desc()).limit(limit).all()


def cancel_job(db: Session, job_id: str) -> GenerationJob | None:
    job = db.query(GenerationJob).options(selectinload(GenerationJob.events)).filter(GenerationJob.id == job_id).first()
    if not job:
        return None
    if job.status in (JobStatus.SUCCEEDED.value, JobStatus.CANCELLED.value):
        return job
    job.status = JobStatus.CANCELLED.value
    job.completed_at = _utcnow()
    db.add(JobEvent(job_id=job.id, event_type="CANCELLED", message="Người dùng đã hủy tác vụ."))
    db.commit()
    db.refresh(job)
    if job.job_type == "REFERENCE_VIDEO_ANALYSIS":
        worker = get_worker_status(db)
        if not worker.get("online"):
            import threading
            from app.services.reference_service import _run_job_in_background_thread

            threading.Thread(
                target=_run_job_in_background_thread,
                args=(job.id, None),
                daemon=True,
            ).start()
    return job


def retry_job(db: Session, job_id: str) -> GenerationJob | None:
    job = db.query(GenerationJob).options(selectinload(GenerationJob.events)).filter(GenerationJob.id == job_id).first()
    if not job:
        return None
    if job.status not in (JobStatus.FAILED.value, JobStatus.CANCELLED.value):
        raise ValueError("Chỉ có thể thử lại các tác vụ đang ở trạng thái Thất bại hoặc Đã hủy.")
    if job.job_type == "VIDEO_TAKE_GENERATION" and job.provider_task_id and job.error_code in ("TIMEOUT", "UNKNOWN", None):
        raise ValueError(
            "Không tự động thử lại tác vụ tạo video tốn phí khi mã tác vụ nhà cung cấp (provider_task_id) chưa rõ kết quả. "
            "Hãy kiểm tra trực tiếp trạng thái tài khoản trước khi tạo take mới."
        )
    job.status = JobStatus.QUEUED.value
    job.progress = 0
    job.retry_count += 1
    job.error_code = None
    job.error_message = None
    job.completed_at = None
    db.add(
        JobEvent(
            job_id=job.id,
            event_type="RETRY_QUEUED",
            message=f"Đưa tác vụ vào hàng đợi thử lại (lần #{job.retry_count}).",
        )
    )
    db.commit()
    db.refresh(job)
    if job.job_type == "REFERENCE_VIDEO_ANALYSIS":
        worker = get_worker_status(db)
        if not worker.get("online"):
            import threading
            from app.services.reference_service import _run_job_in_background_thread

            threading.Thread(
                target=_run_job_in_background_thread,
                args=(job.id, None),
                daemon=True,
            ).start()
    return job


def get_dashboard_summary(db: Session) -> DashboardSummaryResponse:
    app_settings = get_app_settings_payload(db)
    projects = (
        db.query(Project)
        .options(selectinload(Project.brief), selectinload(Project.script).selectinload(Script.versions))
        .filter(Project.is_deleted.is_(False))
        .order_by(Project.updated_at.desc())
        .all()
    )
    knowledge_count = sum(1 for p in projects if p.project_type == ProjectType.KNOWLEDGE.value)
    film_count = sum(1 for p in projects if p.project_type == ProjectType.AI_FILM.value)
    approved_scripts = sum(1 for p in projects if p.status == ProjectStatus.SCRIPT_APPROVED.value)

    recent_projects = []
    for p in projects[:6]:
        versions = p.script.versions if p.script else []
        current_ver = None
        if p.script and versions:
            current_ver = next((v for v in versions if v.id == p.script.current_version_id), versions[0])
        sec_count = len(current_ver.structured_sections_json or []) if current_ver else 0
        recent_projects.append(
            {
                "id": p.id,
                "title": p.title,
                "project_type": p.project_type,
                "status": p.status,
                "platform": p.platform,
                "aspect_ratio": p.aspect_ratio,
                "target_duration_sec": p.target_duration_sec,
                "category": p.brief.category if p.brief else "",
                "sections_count": sec_count,
                "versions_count": len(versions),
                "updated_at": p.updated_at.isoformat(),
            }
        )

    jobs = db.query(GenerationJob).order_by(GenerationJob.created_at.desc()).limit(20).all()
    active_jobs = [
        {
            "id": j.id,
            "project_id": j.project_id,
            "job_type": j.job_type,
            "provider": j.provider,
            "model": j.model,
            "status": j.status,
            "progress": j.progress,
            "created_at": j.created_at.isoformat(),
        }
        for j in jobs
        if j.status in (JobStatus.PENDING.value, JobStatus.QUEUED.value, JobStatus.RUNNING.value, JobStatus.WAITING_PROVIDER.value)
    ]
    completed_jobs_count = sum(1 for j in jobs if j.status == JobStatus.SUCCEEDED.value)

    usage = get_usage_summary(db)

    activities: list[ActivityItem] = []
    for j in jobs[:6]:
        activities.append(
            ActivityItem(
                id=f"job-{j.id}",
                title=f"Tác vụ {j.job_type}",
                subtitle=f"{j.provider}" + (f" · {j.model}" if j.model else ""),
                category="Tác vụ AI",
                status=j.status,
                timestamp_utc=j.updated_at,
                project_id=j.project_id,
            )
        )
    recent_approvals = db.query(Approval).order_by(Approval.created_at.desc()).limit(5).all()
    for a in recent_approvals:
        activities.append(
            ActivityItem(
                id=f"approval-{a.id}",
                title=f"Đã duyệt {a.target_type}",
                subtitle=a.user_note or "Xác nhận chất lượng nội dung",
                category="Phê duyệt",
                status=a.state,
                timestamp_utc=a.created_at,
                project_id=a.project_id,
            )
        )
    activities.sort(key=lambda item: item.timestamp_utc, reverse=True)

    providers = list_provider_configs(db)
    gemini_cfg = next((p for p in providers if p.provider_key == "gemini_text"), None)
    ffmpeg_info = detect_ffmpeg()

    return DashboardSummaryResponse(
        profile_name=app_settings.creator_name,
        profile_role=app_settings.creator_role,
        total_projects=len(projects),
        knowledge_projects=knowledge_count,
        ai_film_projects=film_count,
        approved_scripts=approved_scripts,
        active_jobs_count=len(active_jobs),
        completed_jobs_count=completed_jobs_count,
        recent_projects=recent_projects,
        active_jobs=active_jobs,
        usage_this_month={
            "total_requests": usage.total_requests,
            "total_tokens": usage.total_tokens,
            "total_input_tokens": usage.total_input_tokens,
            "total_output_tokens": usage.total_output_tokens,
            "total_estimated_cost_usd": usage.total_estimated_cost_usd,
            "monthly_budget_usd": usage.monthly_budget_usd,
            "by_capability": usage.by_capability,
        },
        recent_activities=activities[:8],
        gemini_configured=bool(gemini_cfg and gemini_cfg.configured),
        gemini_model=gemini_cfg.default_model if gemini_cfg else None,
        ffmpeg_available=bool(ffmpeg_info["available"]),
    )
