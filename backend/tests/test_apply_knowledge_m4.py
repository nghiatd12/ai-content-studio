from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.services.knowledge_apply_service import check_originality_against_sources
from tests.conftest import MockTextProviderForTests
from tests.test_reference_lab_m2 import _generate_real_mp4_fixture


def test_m4_retrieve_preview_and_apply_knowledge_end_to_end(
    client: TestClient,
    mock_provider: MockTextProviderForTests,
    tmp_path: Path,
) -> None:
    # 1. Seed M2 -> M3 knowledge (real FFmpeg fixture -> analyze -> save approved insight into StyleCollection)
    mp4_path = _generate_real_mp4_fixture(tmp_path / "m4_ref.mp4")
    with mp4_path.open("rb") as fh:
        ref = client.post(
            "/api/v1/references/uploads",
            files={"file": ("m4_ref.mp4", fh, "video/mp4")},
            data={"title": "Video Nguồn Phân Tích Kỹ Thuật Mở Đầu"},
        ).json()
    an = client.post(f"/api/v1/references/{ref['id']}/analyze", json={"run_async": False}).json()
    insights = an["reference"]["latest_analysis"]["insights"]

    saved = client.post(
        "/api/v1/knowledge/from-insights",
        json={
            "reference_video_id": ref["id"],
            "insight_ids": [insights[0]["id"], insights[1]["id"]],
            "new_collection_name": "Phong cách Tài liệu Kiểm thử",
            "new_collection_category": "documentary",
        },
    ).json()
    style_id = saved["style_collection"]["id"]

    # 2. Preview retrieval (FTS5 + selected style)
    prev_res = client.post(
        "/api/v1/knowledge/retrieve-preview",
        json={
            "topic": "Giải mã công nghệ pin thể rắn cho xe điện tương lai",
            "style_ids": [style_id],
            "application_mode": "COMBINED",
            "include_fts_suggestions": True,
        },
    )
    assert prev_res.status_code == 200
    preview = prev_res.json()
    assert preview["selected_styles_count"] == 1
    assert preview["total_retrieved_techniques"] == 2
    assert preview["source_videos_count"] == 1

    # 3. Apply learned knowledge to create a brand-new original Knowledge project
    apply_res = client.post(
        "/api/v1/knowledge/apply-to-project",
        json={
            "topic": "Giải mã công nghệ pin thể rắn cho xe điện tương lai",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "target_duration_sec": 240,
            "style_ids": [style_id],
            "application_mode": "COMBINED",
            "originality_strictness": "HIGH",
        },
    )
    assert apply_res.status_code == 200, apply_res.text
    applied = apply_res.json()
    project_id = applied["project_id"]

    assert applied["project_status"] == "SCRIPT_REVIEW"
    assert applied["script"]["current_version"]["version_no"] == 1
    assert len(applied["script"]["current_version"]["structured_sections_json"]) == 3
    assert len(applied["storyboard_proposals"]) == 2
    assert len(applied["applications"]) == 1
    assert applied["applications"][0]["technique_name"] == "Mở đầu trực diện không fade-in"
    assert applied["applications"][0]["source_video_title"] == "Video Nguồn Phân Tích Kỹ Thuật Mở Đầu"
    assert applied["originality_check"]["passed"] is True
    assert applied["originality_check"]["checked_source_transcripts"] == 1
    assert applied["originality_check"]["max_source_overlap_percent"] == 0.0
    assert applied["usage"]["total_tokens"] == 1530

    # Verify prompt sent to Gemini contained the retrieved technique & originality constraints
    prompt_sent = str(mock_provider.calls[-1]["prompt"])
    assert "Mở đầu trực diện không fade-in" in prompt_sent
    assert "pin thể rắn" in prompt_sent

    # 4. Verify persistence as standard M1 Project + Style Applications + Style usage_count++
    proj = client.get(f"/api/v1/projects/{project_id}").json()
    assert proj["project_type"] == "KNOWLEDGE"
    assert proj["status"] == "SCRIPT_REVIEW"

    apps = client.get(f"/api/v1/knowledge/projects/{project_id}/applications").json()
    assert len(apps) == 1
    assert apps[0]["collection_id"] == style_id

    style_after = client.get(f"/api/v1/knowledge/styles/{style_id}").json()
    assert style_after["usage_count"] == 1


def test_m4_apply_without_any_knowledge_returns_400(client: TestClient) -> None:
    res = client.post(
        "/api/v1/knowledge/apply-to-project",
        json={
            "topic": "Chủ đề hoàn toàn mới chưa có tri thức nào",
            "style_ids": [],
            "technique_ids": [],
            "include_fts_suggestions": True,
        },
    )
    assert res.status_code == 400


def test_originality_guard_flags_copied_transcript(temp_db_session) -> None:
    db, _factory = temp_db_session
    from app.models import ReferenceVideo, VideoTranscript

    ref = ReferenceVideo(platform="LOCAL", title="Nguồn Gốc", ingest_status="COMPLETED")
    db.add(ref)
    db.flush()
    copied_sentence = (
        "Máy tính truyền thống xử lý dữ liệu bằng bit chỉ nhận giá trị không hoặc một tại một thời điểm duy nhất."
    )
    db.add(
        VideoTranscript(
            reference_video_id=ref.id,
            language="vi",
            full_text=copied_sentence,
            provider="user_manual",
            status="USER_PROVIDED",
        )
    )
    db.commit()

    # Exact copy -> should FAIL originality guard
    bad = check_originality_against_sources(db, copied_sentence, {ref.id}, strictness="HIGH")
    assert bad.passed is False
    assert bad.max_source_overlap_percent >= 50.0
    assert len(bad.warnings) == 1

    # Brand new original script -> should PASS originality guard
    original = "Pin thể rắn sử dụng lớp điện phân gốm giúp tăng mật độ năng lượng và giảm rủi ro quá nhiệt."
    good = check_originality_against_sources(db, original, {ref.id}, strictness="HIGH")
    assert good.passed is True
    assert good.max_source_overlap_percent == 0.0
