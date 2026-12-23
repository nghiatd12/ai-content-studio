from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.providers.base import ProviderError
from app.providers.gemini_text import GeminiTextProvider
from app.schemas.script import StructuredKnowledgeScriptOutput
from app.services.workflow import WorkflowTransitionError, validate_project_transition
from tests.conftest import MockTextProviderForTests


def test_workflow_state_validation() -> None:
    validate_project_transition("DRAFT", "RESEARCHING")
    validate_project_transition("SCRIPT_REVIEW", "SCRIPT_APPROVED")
    with pytest.raises(WorkflowTransitionError):
        validate_project_transition("DRAFT", "COMPLETED")


def test_full_knowledge_studio_m1_lifecycle(
    client: TestClient,
    mock_provider: MockTextProviderForTests,
) -> None:
    # 1. Create Knowledge project
    create_res = client.post(
        "/api/v1/projects",
        json={
            "title": "Chip Lượng Tử Hoạt Động Thế Nào",
            "project_type": "KNOWLEDGE",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "target_duration_sec": 300,
            "language": "vi",
            "brief": {
                "topic": "Giải thích nguyên lý qubit và chồng chập lượng tử",
                "category": "Công nghệ & Khoa học",
                "target_audience": "Người yêu công nghệ Việt Nam",
                "tone": "Chuyên nghiệp, gần gũi",
                "content_mode": "KNOWLEDGE_BASED",
                "narration_style": "Kể chuyện trực quan",
                "visual_style": "Tài liệu hiện đại",
            },
        },
    )
    assert create_res.status_code == 201
    project = create_res.json()
    project_id = project["id"]
    assert project["status"] == "DRAFT"

    # 2. Add user research source
    src_res = client.post(
        f"/api/v1/projects/{project_id}/sources",
        json={
            "title": "Ghi chú ví dụ đồng xu xoay",
            "source_type": "USER_NOTE",
            "excerpt": "Dùng hình ảnh đồng xu đang xoay để minh họa trạng thái chồng chập.",
            "verification_status": "VERIFIED",
        },
    )
    assert src_res.status_code == 201
    assert src_res.json()["title"] == "Ghi chú ví dụ đồng xu xoay"

    # 3. Generate structured script
    gen_res = client.post(
        f"/api/v1/projects/{project_id}/generate-script",
        json={"custom_instruction": "Tập trung vào ví dụ dễ hiểu cho người mới."},
    )
    assert gen_res.status_code == 200
    gen_data = gen_res.json()
    assert gen_data["project_status"] == "SCRIPT_REVIEW"
    assert gen_data["script"]["current_version"]["version_no"] == 1
    assert len(gen_data["script"]["current_version"]["structured_sections_json"]) == 3
    assert len(gen_data["script"]["current_version"]["fact_check_warnings_json"]) == 1
    assert gen_data["usage"]["total_tokens"] == 1100

    # Verify user source was passed to prompt builder
    assert "Ghi chú ví dụ đồng xu xoay" in str(mock_provider.calls[0]["prompt"])

    # 4. Manual edit + save new version v2
    sections = list(gen_data["script"]["current_version"]["structured_sections_json"])
    sections[0]["narration_text"] = "Câu mở đầu đã được người dùng biên tập lại thủ công."
    edit_res = client.patch(
        f"/api/v1/projects/{project_id}/script",
        json={
            "sections": sections,
            "change_summary": "Chỉnh tay câu hook",
            "create_new_version": True,
        },
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["current_version"]["version_no"] == 2
    assert len(edit_res.json()["versions"]) == 2

    # 5. AI Rewrite Hook -> v3
    rewrite_res = client.post(
        f"/api/v1/projects/{project_id}/script/rewrite-section",
        json={
            "section_id": "sec-01",
            "action": "REGENERATE_HOOK",
            "instruction": "Ngắn gọn hơn và gây tò mò mạnh hơn.",
        },
    )
    assert rewrite_res.status_code == 200
    assert rewrite_res.json()["script"]["current_version"]["version_no"] == 3

    # 6. Approve script
    approve_res = client.post(
        f"/api/v1/projects/{project_id}/approve-script",
        json={"user_note": "Nội dung đạt chuẩn, sẵn sàng chuyển sang M5 phân cảnh."},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["project_status"] == "SCRIPT_APPROVED"
    assert approve_res.json()["script"]["approval_status"] == "APPROVED"

    # 7. Verify persistence across fresh GETs (simulating restart)
    detail = client.get(f"/api/v1/projects/{project_id}").json()
    assert detail["status"] == "SCRIPT_APPROVED"
    assert detail["current_version_no"] == 3
    assert len(detail["approvals"]) == 1

    # 8. Verify real usage ledger & jobs recorded
    usage = client.get("/api/v1/usage/summary").json()
    assert usage["total_requests"] == 2
    assert usage["total_tokens"] == 1400
    assert usage["total_estimated_cost_usd"] is None

    jobs = client.get("/api/v1/jobs").json()
    assert len(jobs) == 2
    assert all(j["status"] == "SUCCEEDED" for j in jobs)


def test_provider_failure_returns_normalized_error_and_records_failed_job(
    client: TestClient,
    mock_provider: MockTextProviderForTests,
) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Test Lỗi Provider", "project_type": "KNOWLEDGE"},
    ).json()

    mock_provider.fail_with = ProviderError(
        code="QUOTA_EXCEEDED",
        message="Đã vượt hạn mức Gemini API.",
        retryable=True,
        status_code=429,
    )
    res = client.post(f"/api/v1/projects/{proj['id']}/generate-script", json={})
    assert res.status_code == 429
    err = res.json()
    assert err["code"] == "QUOTA_EXCEEDED"
    assert err["retryable"] is True

    # Project should safely revert from RESEARCHING back to DRAFT
    reloaded = client.get(f"/api/v1/projects/{proj['id']}").json()
    assert reloaded["status"] == "DRAFT"

    jobs = client.get("/api/v1/jobs").json()
    assert jobs[0]["status"] == "FAILED"
    assert jobs[0]["error_code"] == "QUOTA_EXCEEDED"


def test_real_gemini_provider_without_key_raises_clean_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    provider = GeminiTextProvider(api_key="")
    assert provider.is_configured() is False
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_structured(
            system_instruction="test",
            prompt="test",
            response_schema=StructuredKnowledgeScriptOutput,
        )
    assert exc_info.value.code == "PROVIDER_NOT_CONFIGURED"
    assert exc_info.value.status_code == 400


@pytest.mark.live_gemini
def test_live_gemini_smoke_opt_in() -> None:
    if os.environ.get("RUN_LIVE_GEMINI_SMOKE") != "1" or not os.environ.get("GEMINI_API_KEY"):
        pytest.skip("Set RUN_LIVE_GEMINI_SMOKE=1 and GEMINI_API_KEY to run live smoke test.")
    provider = GeminiTextProvider()
    conn = provider.test_connection()
    assert conn.ok is True
