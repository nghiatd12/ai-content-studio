from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.logging import redact_secrets
from app.models import GenerationJob, JobStatus
from app.worker.runner import run_once


def test_root_and_api_health(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"]["ok"] is True
    assert body["storage"]["ok"] is True
    assert len(body["providers"]) >= 5

    res_v1 = client.get("/api/v1/health")
    assert res_v1.status_code == 200
    assert res_v1.json()["app_name"] == "AI Content Studio"


def test_dashboard_empty_state_no_fake_data(client: TestClient) -> None:
    res = client.get("/api/v1/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["total_projects"] == 0
    assert data["recent_projects"] == []
    assert data["active_jobs"] == []
    assert data["usage_this_month"]["total_tokens"] == 0
    assert data["usage_this_month"]["total_estimated_cost_usd"] is None


def test_providers_and_settings_roundtrip(client: TestClient) -> None:
    providers = client.get("/api/v1/providers").json()
    gemini = next(p for p in providers if p["provider_key"] == "gemini_text")
    assert gemini["implementation_status"] == "IMPLEMENTED"
    assert "AIza" not in (gemini.get("masked_credential") or "") or "••••" in gemini["masked_credential"]

    upd = client.patch(
        "/api/v1/providers/gemini_text",
        json={"default_model": "gemini-2.5-flash", "region": "global"},
    )
    assert upd.status_code == 200
    assert upd.json()["default_model"] == "gemini-2.5-flash"

    # Settings persistence
    s_res = client.patch(
        "/api/v1/settings",
        json={
            "creator_name": "Studio Cá Nhân Test",
            "creator_role": "Biên kịch & Đạo diễn",
            "workspace_name": "AI Content Studio Local",
            "ui_language": "vi",
            "timezone": "Asia/Ho_Chi_Minh",
            "default_platform": "YOUTUBE",
            "default_aspect_ratio": "16:9",
            "default_resolution": "1080p",
            "default_fps": 30,
            "monthly_budget_usd": 25.0,
            "budget_warning_percent": 80,
            "max_takes_per_scene": 2,
            "max_retries": 2,
        },
    )
    assert s_res.status_code == 200
    assert s_res.json()["settings"]["creator_name"] == "Studio Cá Nhân Test"
    assert s_res.json()["settings"]["monthly_budget_usd"] == 25.0


def test_secret_redaction_strips_api_keys() -> None:
    fake_key = "AIzaSy" + "AbCdEfGhIjKlMnOpQrStUvWxYz12345"
    sample = f"Failed calling endpoint with key={fake_key} and Bearer eyJhbGciOiJIUzI1NiJ9"
    redacted = redact_secrets(sample)
    assert fake_key[:10] not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "[REDACTED]" in redacted


def test_worker_claims_and_completes_ping_job(temp_db_session) -> None:
    db, _factory = temp_db_session
    job = GenerationJob(
        job_type="SYSTEM_PING",
        provider="local",
        status=JobStatus.QUEUED.value,
        input_json={"check": True},
    )
    db.add(job)
    db.commit()

    processed = run_once(db)
    assert processed is True
    db.refresh(job)
    assert job.status == JobStatus.SUCCEEDED.value
    assert job.progress == 100
