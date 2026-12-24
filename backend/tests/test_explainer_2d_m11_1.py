from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_m11_1_explainer_2d_catalog_data_driven_steps_and_scene_patch(client: TestClient) -> None:
    # 1. Verify catalog exposes all 12 reusable components, 14 objects, 4 themes & FREE_ONLY status
    cat = client.get("/api/v1/explainer-2d/catalog")
    assert cat.status_code == 200
    data = cat.json()
    assert data["production_mode"] == "EXPLAINER_2D"
    assert data["free_only_active"] is True
    assert len(data["reusable_components"]) == 12
    assert len(data["composition_presets"]) == 5
    assert len(data["transition_presets"]) == 5
    assert len(data["character_actions"]) == 6
    assert len(data["objects"]) == 14
    assert len(data["themes"]) == 4

    # 2. Create project & generate custom data-driven process (proving NOT hardcoded to a single farm template!)
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Test M11.1 Solar Microgrid Explainer", "platform": "TIKTOK", "aspect_ratio": "9:16"},
    ).json()
    pid = proj["id"]

    gen = client.post(
        f"/api/v1/explainer-2d/projects/{pid}/generate",
        json={
            "topic": "Quy trình điện mặt trời gia đình 2 bước",
            "theme_key": "SOLAR_MICROGRID",
            "aspect_ratio": "9:16",
            "fps": 30,
            "timing_provenance": "AUDIO_ANALYSIS_DRAFT",
            "custom_steps": [
                {
                    "step_number": 1,
                    "step_label": "BƯỚC 1 · HẤP THỤ NẮNG",
                    "title": "Pin mặt trời thu ánh nắng tạo điện DC",
                    "duration_seconds": 3.0,
                    "narration_segment": "Tấm pin trên mái hấp thụ ánh nắng chuyển hóa thành dòng điện một chiều.",
                    "caption_phrases": ["Tấm pin trên mái hấp thụ nắng", "tạo ra dòng điện một chiều."],
                    "camera_motion": "PAN_X",
                    "water_state": "CLEAN",
                    "character_action": "POINT",
                    "highlight_objects": ["SOLAR_PANEL", "BATTERY_BANK"],
                    "cause_label": "Ánh nắng chiếu mái",
                    "effect_label": "Sạc đầy pin lưu trữ",
                    "callout_text": "Pin mặt trời 5kW",
                    "metric_label": "Công suất",
                    "metric_value": "92%",
                    "metric_progress_pct": 92.0,
                },
                {
                    "step_number": 2,
                    "step_label": "BƯỚC 2 · LƯU TRỮ & SỬ DỤNG",
                    "title": "Hệ pin lưu trữ cấp điện ổn định ban đêm",
                    "duration_seconds": 3.0,
                    "narration_segment": "Điện sạch lưu trong pin giúp ngôi nhà hoạt động ổn định cả ban đêm.",
                    "caption_phrases": ["Điện sạch lưu trữ trong pin", "nuôi cả ngôi nhà ban đêm."],
                    "camera_motion": "ZOOM_CUTAWAY",
                    "water_state": "OXYGENATED",
                    "character_action": "CELEBRATE",
                    "highlight_objects": ["BATTERY_BANK", "SENSOR_GAUGE"],
                },
            ],
        },
    )
    assert gen.status_code == 201
    rec = gen.json()
    assert rec["production_mode"] == "EXPLAINER_2D"
    assert len(rec["composition"]["scenes"]) == 2
    assert all(s["renderer"] == "EXPLAINER_2D" for s in rec["composition"]["scenes"])

    # 3. Patch ONLY scene 1 without overwriting scene 2
    sc1_id = rec["composition"]["scenes"][0]["scene_id"]
    patched = client.put(
        f"/api/v1/explainer-2d/projects/{pid}/scenes/{sc1_id}",
        json={
            "title": "Pin mặt trời thế hệ mới siêu hiệu suất",
            "water_state": "OXYGENATED",
            "caption_phrases": ["Pin mặt trời thế hệ mới", "tạo điện sạch 0 đồng."],
            "timing_provenance": "USER_EDITED",
        },
    )
    assert patched.status_code == 200
    p_scenes = patched.json()["composition"]["scenes"]
    assert p_scenes[0]["explainer_2d_scene"]["title"] == "Pin mặt trời thế hệ mới siêu hiệu suất"
    assert p_scenes[0]["explainer_2d_scene"]["timingProvenance"] == "USER_EDITED"
    assert p_scenes[1]["title"] == "Hệ pin lưu trữ cấp điện ổn định ban đêm"


def test_m11_1_explainer_2d_real_preview_render_and_contact_sheet(client: TestClient) -> None:
    """Integration test: real 4-second EXPLAINER_2D MP4 render + rendered Contact Sheet + QA checks."""
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Smoke M11.1 EXPLAINER_2D", "platform": "TIKTOK", "aspect_ratio": "9:16"},
    ).json()
    pid = proj["id"]

    client.post(
        f"/api/v1/explainer-2d/projects/{pid}/generate",
        json={
            "topic": "Lọc nước sinh học nhanh",
            "theme_key": "BIO_FILTRATION_GARDEN",
            "custom_steps": [
                {
                    "step_number": 1,
                    "step_label": "BƯỚC 1",
                    "title": "Lọc sạch cặn qua tầng cát sỏi",
                    "duration_seconds": 3.0,
                    "narration_segment": "Nước đi qua tầng lọc cát sỏi sạch.",
                    "caption_phrases": ["Nước đi qua tầng lọc cát sỏi sạch."],
                    "camera_motion": "ZOOM_CUTAWAY",
                    "water_state": "FILTERING",
                    "character_action": "OPERATE_VALVE",
                    "highlight_objects": ["WATER_PUMP", "FILTER_MEDIA"],
                },
            ],
        },
    )

    r = client.post(
        f"/api/v1/explainer-2d/projects/{pid}/render",
        json={"title": "Smoke M11.1", "preset": "PREVIEW_540P", "fps": 15, "generate_contact_sheet": True},
    )
    assert r.status_code == 201
    out = r.json()
    assert out["production_mode"] == "EXPLAINER_2D"
    assert out["width"] == 540 and out["height"] == 960
    assert out["qa_overall_status"] == "PASS"
    assert Path(out["render_output"]["local_file_path"]).exists()
    assert out["contact_sheet_path"] and Path(out["contact_sheet_path"]).exists()


def test_m11_1_1_composition_diversity_honest_illustrative_data_and_visual_qa(client: TestClient) -> None:
    """Verify M11.1.1: 5 distinct compositions (0 consecutive repeats), honest ILLUSTRATIVE metrics (0 fake %), and 7-point QA."""
    from app.schemas.remotion import MotionCompositionPayload
    from app.services.explainer_2d_service import run_explainer_2d_visual_qa_checks

    proj = client.post(
        "/api/v1/projects",
        json={"title": "Test M11.1.1 Polish", "platform": "TIKTOK", "aspect_ratio": "9:16"},
    ).json()
    pid = proj["id"]

    # Generate default 8-scene M11.1.1 composition
    gen = client.post(
        f"/api/v1/explainer-2d/projects/{pid}/generate",
        json={"topic": "Hệ thống lọc nước & điện mặt trời tuần hoàn", "theme_key": "BIO_FILTRATION_GARDEN"},
    )
    assert gen.status_code == 201
    comp = MotionCompositionPayload.model_validate(gen.json()["composition"])
    assert len(comp.scenes) == 8

    # Check >= 4 distinct compositions (actually all 5!) & ZERO consecutive repeats
    presets = [s.explainer_2d_scene["compositionPreset"] for s in comp.scenes]
    assert len(set(presets)) == 5
    assert all(presets[i] != presets[i - 1] for i in range(1, len(presets)))

    # Check all 6 upgraded character actions are represented
    actions = {s.explainer_2d_scene["characters"][0]["action"] for s in comp.scenes}
    assert {"WALKING", "OPERATING_EQUIPMENT", "INSPECTING", "EXPLAINING", "POINTING", "REACTING"}.issubset(actions)

    # Check strict data accuracy: every diagram is explicitly ILLUSTRATIVE with zero fabricated %
    for s in comp.scenes:
        diag = s.explainer_2d_scene.get("diagramOverlay")
        assert diag is not None
        assert diag["dataKind"] == "ILLUSTRATIVE"
        assert "%" not in diag["metricValue"]
        assert diag.get("dataSourceNote")

    # Run 7-point Visual QA -> must PASS
    overall, checks = run_explainer_2d_visual_qa_checks(comp)
    assert overall == "PASS"
    keys = {c.check_key for c in checks}
    assert {
        "text_overflow",
        "callout_collision",
        "object_overlap",
        "missing_labels_and_data_accuracy",
        "caption_readability",
        "scene_transition",
        "mobile_safe_area",
    }.issubset(keys)

    # Negative QA check: injecting a fabricated % in ILLUSTRATIVE mode MUST FAIL data accuracy check!
    comp_bad = comp.model_copy(deep=True)
    comp_bad.scenes[0].explainer_2d_scene["diagramOverlay"]["metricValue"] = "99%"
    bad_overall, bad_checks = run_explainer_2d_visual_qa_checks(comp_bad)
    assert bad_overall == "FAIL"
    acc_chk = next(c for c in bad_checks if c.check_key == "missing_labels_and_data_accuracy")
    assert acc_chk.status == "FAIL"
