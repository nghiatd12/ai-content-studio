from __future__ import annotations

from fastapi.testclient import TestClient


def test_filmmaking_style_blueprint_library_shot_plan_captions_and_igpu_guard(client: TestClient) -> None:
    # 1. Hardware Profile detects local GPU/RAM honestly
    hw = client.get("/api/v1/filmmaking/hardware-profile")
    assert hw.status_code == 200, hw.text
    hw_data = hw.json()
    assert hw_data["total_ram_gb"] > 0
    assert hw_data["recommended_three_concurrency"] >= 1

    # 2. Creative Memory — Style Blueprint CRUD, versioning, restore, approval, RAG context (no fine-tuning)
    bp_create = client.post(
        "/api/v1/style-blueprints",
        json={"title": "Thành Phố Hoạt Hình 2D-trong-3D"},
    )
    assert bp_create.status_code == 201, bp_create.text
    bp = bp_create.json()
    bp_id = bp["id"]
    assert bp["version_no"] == 1
    assert "# STYLE_BLUEPRINT.md" in bp["markdown_content"]

    bp_upd = client.put(
        f"/api/v1/style-blueprints/{bp_id}",
        json={
            "markdown_content": bp["markdown_content"] + "\n\n## Ghi chú đạo diễn\nƯu tiên góc máy dolly-in chậm.",
            "change_note": "Thêm ghi chú đạo diễn",
        },
    )
    assert bp_upd.status_code == 200
    assert bp_upd.json()["version_no"] == 2

    bp_restore = client.put(
        f"/api/v1/style-blueprints/{bp_id}",
        json={"restore_version_no": 1},
    )
    assert bp_restore.status_code == 200
    assert bp_restore.json()["version_no"] == 3

    bp_app = client.post(
        f"/api/v1/style-blueprints/{bp_id}/approve",
        json={"user_note": "Duyệt Style Blueprint"},
    )
    assert bp_app.status_code == 200
    assert bp_app.json()["approval_status"] == "APPROVED"

    rag_ctx = client.get(f"/api/v1/style-blueprints/{bp_id}/director-context")
    assert rag_ctx.status_code == 200
    assert rag_ctx.json()["fine_tuned_model"] is False
    assert rag_ctx.json()["retrieval_method"] == "STRUCTURED_RAG_CREATIVE_MEMORY"

    # 3. Project + Storyboard Scene + Shot Director + Reusable Character/Environment Library
    p1 = client.post(
        "/api/v1/projects",
        json={
            "title": "Dự án Kiểm thử Phim 3D",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "audio_mode": "NARRATION",
        },
    )
    assert p1.status_code == 201
    pid = p1.json()["id"]

    sc = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={
            "title": "Bước vào thành phố tương lai",
            "duration_sec": 3,
            "narration_text": "Lập trình viên trẻ bước vào thành phố tương lai rực rỡ ánh đèn.",
        },
    )
    assert sc.status_code == 201
    scene_id = sc.json()["scenes"][0]["id"]

    shot = client.put(
        f"/api/v1/projects/{pid}/storyboard/scenes/{scene_id}/shot-plan",
        json={
            "shot_size": "Toàn cảnh (Wide Shot)",
            "camera_angle": "Góc thấp nhẹ",
            "camera_movement": "DOLLY_IN",
            "lens_fov": 44,
            "depth_parallax_strength": 0.9,
            "lighting_mood": "Hoàng hôn Neon",
            "atmosphere": "SUNSET_GLOW",
            "renderer_engine": "THREE_2D_IN_3D",
            "transition_in": "FADE",
            "director_notes": "Camera tiến dần theo nhân vật.",
        },
    )
    assert shot.status_code == 200, shot.text
    assert shot.json()["shot_plan"]["renderer_engine"] == "THREE_2D_IN_3D"

    char_lib = client.post(
        "/api/v1/filmmaking/library",
        json={
            "project_id": pid,
            "bible_type": "CHARACTER",
            "name": "Minh — Lập trình viên trẻ",
            "description": "Nhân vật 2D mặc hoodie tím, đeo kính và tai nghe.",
            "spec": {"hoodieColor": "#8B7CFF", "accentColor": "#55B8C8", "glasses": True},
            "is_reusable_library": True,
            "locked": True,
        },
    )
    assert char_lib.status_code == 201
    lib_id = char_lib.json()["id"]
    assert len(client.get("/api/v1/filmmaking/library?bible_type=CHARACTER").json()) >= 1

    # 4. Caption Engine (SEMANTIC_PHRASE + words.json + captions.ass + Vietnamese NFC audit + proofread gating)
    cap = client.post(
        f"/api/v1/projects/{pid}/captions/build",
        json={
            "title": "Phụ đề Thành Phố Tương Lai",
            "preset": "TIKTOK_BOLD_POP",
            "grouping_mode": "SEMANTIC_PHRASE",
            "words_per_group": 4,
            "highlighted_keywords": ["thành phố", "tương lai"],
            "total_duration_sec": 3.0,
        },
    )
    assert cap.status_code == 201, cap.text
    cap_data = cap.json()
    assert cap_data["timing_source"] == "AUDIO_ANALYSIS_DRAFT"
    assert cap_data["proofread_status"] == "DRAFT"
    assert cap_data["semantic_audit"]["verbatim_preserved"] is True
    assert cap_data["semantic_audit"]["unicode_nfc_valid"] is True
    assert cap_data["semantic_audit"]["broken_compounds_count"] == 0
    assert cap_data["word_count"] >= 8
    assert "[V4+ Styles]" in cap_data["ass_content"]
    assert "thành" in cap_data["ass_content"]
    assert cap_data["words_json_url"] is not None
    assert cap_data["captions_ass_url"] is not None

    # 4b. M10.2 AI Director Storyboard Quality Audit & Per-Scene Review API
    sb_audit = client.post(f"/api/v1/projects/{pid}/filmmaking/storyboard-audit")
    assert sb_audit.status_code == 200, sb_audit.text
    assert len(sb_audit.json()["criteria"]) == 6
    first_scene_id = sb_audit.json()["scene_scores"][0]["scene_id"]
    rev = client.patch(
        f"/api/v1/projects/{pid}/filmmaking/scenes/{first_scene_id}/review",
        json={
            "review_status": "APPROVED",
            "camera_shot_type": "ORBIT_SHOT",
            "character_pose": "SIT_LAPTOP_TYPE",
            "environment_preset": "OFFICE_DESK_SITTING",
        },
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["review_status"] == "APPROVED"
    assert rev.json()["environment_preset"] == "OFFICE_DESK_SITTING"

    # Unproofread captions blocked unless approved
    blocked_unproofread = client.post(
        f"/api/v1/projects/{pid}/filmmaking/dual-render",
        json={
            "preset_key": "PREVIEW_540P",
            "fps": 15,
            "render_clean_master": False,
            "render_captioned_final": True,
            "allow_unproofread_captions": False,
        },
    )
    assert blocked_unproofread.status_code == 400

    # Approve proofread captions
    cap_app = client.put(
        f"/api/v1/projects/{pid}/captions",
        json={"approve_proofread": True},
    )
    assert cap_app.status_code == 200
    assert cap_app.json()["proofread_status"] == "APPROVED"

    # 1440p gated on integrated GPU without explicit confirmation
    if not hw_data["cuda_available"]:
        blocked_1440 = client.post(
            f"/api/v1/projects/{pid}/filmmaking/dual-render",
            json={
                "preset_key": "HIGH_VERTICAL_1440P",
                "fps": 30,
                "confirm_high_res_on_igpu": False,
            },
        )
        assert blocked_1440.status_code == 400

    # 5. Pre-render 10-point QA check (including title bounds & black borders)
    qa = client.get(f"/api/v1/projects/{pid}/filmmaking/qa-check")
    assert qa.status_code == 200, qa.text
    check_keys = {c["check_key"] for c in qa.json()["checks"]}
    assert len(qa.json()["checks"]) == 10
    assert "black_borders" in check_keys
    assert "title_bounds" in check_keys
    assert "# RENDER_REPORT.md" in qa.json()["markdown_report"]


def test_real_three_js_2d_in_3d_preview_dual_render(client: TestClient) -> None:
    """Real Windows Three.js + Remotion low-res preview render producing Clean Master + Captioned Final + QA Report."""
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "Three.js 2D-in-3D Preview Test",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "audio_mode": "NARRATION",
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    sc = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={
            "title": "Cảnh 3D Thành phố",
            "duration_sec": 2,
            "narration_text": "Thành phố tương lai rực sáng.",
        },
    )
    scene_id = sc.json()["scenes"][0]["id"]

    # Configure real THREE_2D_IN_3D scene
    comp_res = client.put(
        f"/api/v1/projects/{pid}/remotion",
        json={
            "production_mode": "MOTION_GRAPHICS",
            "aspect_ratio": "9:16",
            "fps": 30,
            "composition": {
                "title": "Three.js 2D-in-3D Test",
                "production_mode": "MOTION_GRAPHICS",
                "audio_mode": "NARRATION",
                "width": 540,
                "height": 960,
                "fps": 15,
                "scenes": [
                    {
                        "scene_id": scene_id,
                        "scene_code": "SC-01",
                        "title": "Thành phố 3D",
                        "duration_sec": 2.0,
                        "renderer": "THREE_2D_IN_3D",
                        "transition_in": "FADE",
                        "three_scene": {
                            "environment": {
                                "preset": "FUTURISTIC_CITY",
                                "atmosphere": "SUNSET_GLOW",
                                "showHoverTrain": True,
                                "showDrones": True,
                                "particleCount": 16,
                            },
                            "camera": {
                                "movement": "DOLLY_IN",
                                "fov": 44,
                                "startPos": [0, 2.2, 8.8],
                                "endPos": [0, 2.0, 6.4],
                                "lookAt": [0, 1.5, 0],
                            },
                            "character": {
                                "enabled": True,
                                "pose": "WALKING",
                                "mood": "HAPPY",
                                "hoodieColor": "#8B7CFF",
                                "startPosition": [-0.3, 0, 1.2],
                                "endPosition": [0.3, 0, 1.2],
                            },
                        },
                        "typography": {
                            "kicker": "THREE.JS + REMOTION",
                            "headline": "Thành Phố Tương Lai",
                            "subheadline": "2D trong không gian 3D",
                        },
                    }
                ],
            },
        },
    )
    assert comp_res.status_code == 200, comp_res.text

    cap = client.post(
        f"/api/v1/projects/{pid}/captions/build",
        json={
            "transcript_text": "Thành phố tương lai rực sáng.",
            "highlighted_keywords": ["tương lai"],
            "total_duration_sec": 2.0,
        },
    )
    assert cap.status_code == 201
    assert client.put(f"/api/v1/projects/{pid}/captions", json={"approve_proofread": True}).status_code == 200

    dual = client.post(
        f"/api/v1/projects/{pid}/filmmaking/dual-render",
        json={
            "title": "Three.js Preview",
            "preset_key": "PREVIEW_540P",
            "fps": 15,
            "render_clean_master": True,
            "render_captioned_final": True,
        },
    )
    assert dual.status_code == 201, dual.text
    d = dual.json()
    assert d["clean_master"]["status"] == "SUCCEEDED"
    assert d["clean_master"]["target_width"] == 540
    assert d["clean_master"]["target_height"] == 960
    assert d["clean_master"]["size_bytes"] > 10_000
    assert d["captioned_final"]["status"] == "SUCCEEDED"
    assert d["captioned_final"]["burn_subtitles"] is True
    assert d["qa_report"]["overall_status"] in ("PASS", "PASS_WITH_WARNINGS")
