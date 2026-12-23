from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from tests.test_reference_lab_m2 import _generate_real_mp4_fixture


def test_m2_report_to_m3_knowledge_base_fts5_provenance(
    client: TestClient,
    tmp_path: Path,
) -> None:
    # 1. Upload & analyze a real FFmpeg MP4 fixture (M2)
    mp4_path = _generate_real_mp4_fixture(tmp_path / "m3_source.mp4")
    with mp4_path.open("rb") as fh:
        ref = client.post(
            "/api/v1/references/uploads",
            files={"file": ("m3_source.mp4", fh, "video/mp4")},
            data={"title": "Bí mật Ánh sáng Low-Key Tài liệu"},
        ).json()
    ref_id = ref["id"]

    an_res = client.post(f"/api/v1/references/{ref_id}/analyze", json={"run_async": False})
    assert an_res.status_code == 200
    insights = an_res.json()["reference"]["latest_analysis"]["insights"]
    assert len(insights) == 2

    # 2. Save ONLY the first user-approved insight into a new StyleCollection
    chosen_id = insights[0]["id"]
    save_res = client.post(
        "/api/v1/knowledge/from-insights",
        json={
            "reference_video_id": ref_id,
            "insight_ids": [chosen_id],
            "new_collection_name": "Ánh sáng Low-Key & Nhịp cắt Tài liệu",
            "new_collection_category": "documentary",
            "new_collection_summary": "Phong cách tương phản cao, mở đầu trực diện không fade-in.",
        },
    )
    assert save_res.status_code == 200, save_res.text
    saved = save_res.json()
    assert saved["saved_count"] == 1  # Strictly ONLY the approved insight was imported
    tech = saved["techniques"][0]
    style = saved["style_collection"]
    assert style is not None
    assert style["category_label"] == "Phim tài liệu"

    # Verify strict provenance preserved
    assert tech["source_reference_video_id"] == ref_id
    assert tech["source_video_title"] == "Bí mật Ánh sáng Low-Key Tài liệu"
    assert tech["source_insight_id"] == chosen_id
    assert tech["source_analysis_id"] is not None
    assert tech["evidence_start_ms"] == 0
    assert tech["evidence_end_ms"] == 1000
    assert tech["evidence_keyframe_id"] is not None
    assert tech["evidence_keyframe_url"] is not None

    # Verify Style Detail contains DNA, prompts, example scenes, and source video
    detail = client.get(f"/api/v1/knowledge/styles/{style['id']}").json()
    assert len(detail["techniques"]) == 1
    assert len(detail["sources"]) == 1
    assert detail["sources"][0]["reference_video_id"] == ref_id
    assert len(detail["prompt_templates"]) == 1
    assert len(detail["example_scenes"]) == 1

    # 3. Verify SQLite FTS5 Vietnamese diacritic-insensitive search
    search_res = client.get("/api/v1/knowledge/search", params={"q": "mo dau truc dien"})
    assert search_res.status_code == 200
    sdata = search_res.json()
    assert sdata["engine"] == "SQLite FTS5"
    assert any(t["id"] == tech["id"] for t in sdata["techniques"])
    assert any(s["id"] == style["id"] for s in sdata["styles"])

    search_style = client.get("/api/v1/knowledge/search", params={"q": "anh sang low key"})
    assert search_style.status_code == 200
    assert any(s["id"] == style["id"] for s in search_style.json()["styles"])


def test_technique_edit_merge_split_archive_and_filters(client: TestClient) -> None:
    # Create 2 manual techniques
    t1 = client.post(
        "/api/v1/knowledge/techniques",
        json={
            "name": "J-Cut âm thanh trước 1 giây",
            "category": "fast-paced-editing",
            "explanation": "Đưa lời thoại cảnh sau vào trước khi hình cắt 1 giây.",
            "editing_rhythm": "Nhịp cắt 3.4 giây/cảnh",
            "transition_technique": "J-Cut 1s",
            "prompt_fragment": "Use 1s audio J-cut before visual transitions",
            "tags": ["J-Cut", "Pacing"],
            "user_rating": 5,
        },
    ).json()
    t2 = client.post(
        "/api/v1/knowledge/techniques",
        json={
            "name": "Match Cut chuyển động máy",
            "category": "camera-movement",
            "explanation": "Ghép hai cảnh cùng hướng trượt máy quay.",
            "camera_movement": "Slider ngang phải sang trái",
            "transition_technique": "Motion Match Cut",
            "prompt_fragment": "Motion match cut across consecutive shots",
            "tags": ["Match Cut", "Camera"],
            "user_rating": 4,
        },
    ).json()

    # Edit t1
    upd = client.patch(
        f"/api/v1/knowledge/techniques/{t1['id']}",
        json={"user_notes": "Rất hiệu quả cho video giải thích công nghệ.", "tags": ["J-Cut", "Tech"]},
    )
    assert upd.status_code == 200
    assert "Tech" in upd.json()["tags"]

    # FTS5 finds updated note
    found = client.get("/api/v1/knowledge/search", params={"q": "giai thich cong nghe"}).json()
    assert any(t["id"] == t1["id"] for t in found["techniques"])

    # Merge t1 + t2 -> archives originals and combines craft details
    merged_res = client.post(
        "/api/v1/knowledge/techniques/merge",
        json={
            "source_technique_ids": [t1["id"], t2["id"]],
            "merged_name": "Bộ kỹ thuật chuyển cảnh mượt J-Cut & Match Cut",
            "category": "fast-paced-editing",
            "archive_originals": True,
        },
    )
    assert merged_res.status_code == 200
    merged = merged_res.json()
    assert merged["provenance_json"]["origin"] == "MERGED"
    assert "J-Cut 1s" in merged["transition_technique"]
    assert "Motion Match Cut" in merged["transition_technique"]

    # Active list hides archived originals
    active_list = client.get("/api/v1/knowledge/techniques").json()
    assert len(active_list) == 1
    assert active_list[0]["id"] == merged["id"]

    # Include archived reveals all 3
    all_list = client.get("/api/v1/knowledge/techniques", params={"include_archived": True}).json()
    assert len(all_list) == 3

    # Split merged technique into 2 parts
    split_res = client.post(
        f"/api/v1/knowledge/techniques/{merged['id']}/split",
        json={
            "archive_original": True,
            "parts": [
                {"name": "J-Cut Mở Cảnh", "explanation": "Áp dụng cho mở cảnh hội thoại."},
                {"name": "Match Cut B-Roll", "explanation": "Áp dụng khi cắt sang B-Roll."},
            ],
        },
    )
    assert split_res.status_code == 200
    parts = split_res.json()
    assert len(parts) == 2
    assert all(p["provenance_json"]["split_from_id"] == merged["id"] for p in parts)

    # Create StyleCollection and compare endpoint
    st = client.post(
        "/api/v1/knowledge/styles",
        json={
            "name": "Bộ Dựng Tài Liệu Hiện Đại",
            "summary": "Tổng hợp các kỹ thuật dựng mượt.",
            "category": "documentary",
            "technique_ids": [parts[0]["id"], parts[1]["id"]],
            "tags": ["Tài liệu", "Dựng phim"],
        },
    ).json()
    assert len(st["techniques"]) == 2

    cmp_res = client.post(
        "/api/v1/knowledge/compare",
        json={"style_ids": [st["id"]], "technique_ids": [parts[0]["id"], parts[1]["id"]]},
    )
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["styles"]) == 1
    assert len(cmp_res.json()["techniques"]) == 2
