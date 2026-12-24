from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_m10_3_flat_vector_catalog_and_style_memory(client: TestClient) -> None:
    # 1. Verify catalog exposes all 14 SVG assets, 8 colors, 9 layouts, 11 typography styles, 8 transitions
    res = client.get("/api/v1/filmmaking/flat-vector/catalog")
    assert res.status_code == 200
    cat = res.json()
    assert cat["production_mode"] == "FLAT_VECTOR_MUSIC_VIDEO"
    assert len(cat["colors"]) == 8
    assert len(cat["assets"]) == 14
    assert len(cat["layouts"]) == 9
    assert len(cat["typography_styles"]) == 11
    assert len(cat["transitions"]) == 8
    assert [r["key"] for r in cat["supported_aspect_ratios"]] == ["16:9", "9:16"]

    # 2. Create project
    p = client.post(
        "/api/v1/projects",
        json={
            "title": "Test MV Hoạt Hình Phẳng",
            "topic": "Hành trình sáng tạo trong thành phố tương lai",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "audio_mode": "MUSIC_VIDEO",
        },
    ).json()
    pid = p["id"]

    # 3. Save reusable Style Preset in Creative Memory
    sp_res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/save-style-preset",
        json={
            "title": "Bộ màu MV Thành Phố Sáng Tạo",
            "description": "Phong cách phẳng 2D tương phản cao cho MV tiếng Việt",
            "color_presets": ["NAVY", "YELLOW", "CORAL_RED", "ROYAL_BLUE", "CYAN"],
            "typography_presets": ["WordReveal", "PopAnimation", "KaraokeText"],
            "asset_collection": ["AnimatedTrain", "CityBuildings", "RailwayTrack", "Characters", "Stars"],
            "approve_immediately": True,
        },
    )
    assert sp_res.status_code == 201
    sp = sp_res.json()
    assert sp["approval_status"] == "APPROVED"
    assert sp["blueprint_json"]["engine"] == "FLAT_VECTOR_MUSIC_VIDEO"

    # Verify catalog now lists the saved preset
    cat2 = client.get("/api/v1/filmmaking/flat-vector/catalog").json()
    assert any(item["id"] == sp["id"] for item in cat2["saved_style_presets"])

    # 4. Generate 16:9 Horizontal composition using the saved Style Preset
    gen_h = client.post(
        f"/api/v1/projects/{pid}/flat-vector/generate-composition",
        json={
            "topic": "Hành trình sáng tạo trong thành phố tương lai",
            "aspect_ratio": "16:9",
            "fps": 30,
            "bpm": 120,
            "style_blueprint_id": sp["id"],
            "motif_asset": "AnimatedTrain",
        },
    )
    assert gen_h.status_code == 201
    rec_h = gen_h.json()
    assert rec_h["production_mode"] == "FLAT_VECTOR_MUSIC_VIDEO"
    assert rec_h["width"] == 1920 and rec_h["height"] == 1080
    comp_h = rec_h["composition"]
    assert len(comp_h["scenes"]) == 9
    assert all(sc["renderer"] == "FLAT_VECTOR_MV" for sc in comp_h["scenes"])
    assert comp_h["music_sync"]["timing_source"] in ("AUDIO_ANALYSIS_DRAFT", "USER_EDITED", "PROVIDER_SYNCED")

    # 5. Generate 9:16 Vertical composition and verify adaptive geometry (NOT identical / NOT cropped!)
    gen_v = client.post(
        f"/api/v1/projects/{pid}/flat-vector/generate-composition",
        json={
            "topic": "Hành trình sáng tạo trong thành phố tương lai",
            "aspect_ratio": "9:16",
            "fps": 30,
            "bpm": 120,
            "style_blueprint_id": sp["id"],
            "motif_asset": "AnimatedTrain",
        },
    )
    assert gen_v.status_code == 201
    rec_v = gen_v.json()
    assert rec_v["width"] == 1080 and rec_v["height"] == 1920
    objs_h = comp_h["scenes"][1]["flat_vector_scene"]["objects"]
    objs_v = rec_v["composition"]["scenes"][1]["flat_vector_scene"]["objects"]
    assert objs_h != objs_v  # Truly adaptive layout geometry!


def test_m10_3_flat_vector_real_short_mp4_render(client: TestClient) -> None:
    """Smoke-test a real fast 4-second Flat Vector MV render on local Remotion to verify end-to-end MP4 output."""
    p = client.post(
        "/api/v1/projects",
        json={
            "title": "Smoke Test Flat Vector MV",
            "topic": "Thành phố sáng tạo",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "audio_mode": "MUSIC_VIDEO",
        },
    ).json()
    pid = p["id"]

    gen = client.post(
        f"/api/v1/projects/{pid}/flat-vector/generate-composition",
        json={
            "topic": "Thành phố sáng tạo",
            "aspect_ratio": "16:9",
            "fps": 30,
            "bpm": 120,
            "custom_sections": [
                {
                    "section_type": "INTRO",
                    "label": "MỞ ĐẦU",
                    "lines": ["Chuyến tàu sáng tạo băng qua thành phố tương lai"],
                    "duration_sec": 2.0,
                    "color_key": "ROYAL_BLUE",
                    "layout": "HORIZONTAL_JOURNEY",
                    "typography_style": "WordReveal",
                    "transition": "SHAPE_CIRCLE_EXPAND",
                    "highlight_words": ["sáng tạo", "tương lai"],
                },
                {
                    "section_type": "CHORUS",
                    "label": "ĐIỆP KHÚC",
                    "lines": ["Sắc màu bùng nổ theo nhịp giai điệu mới!"],
                    "duration_sec": 2.0,
                    "color_key": "YELLOW",
                    "layout": "CHORUS_HIGHLIGHT",
                    "typography_style": "PopAnimation",
                    "transition": "HORIZONTAL_WIPE",
                    "highlight_words": ["Sắc màu", "bùng nổ"],
                },
            ],
        },
    )
    assert gen.status_code == 201

    render_res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "title": "Smoke Flat Vector MV",
            "fps": 15,
            "render_preview_first": True,
            "render_horizontal_16_9": False,
            "render_vertical_9_16": False,
        },
    )
    assert render_res.status_code == 201
    data = render_res.json()
    prev = data["preview_render"]
    assert prev is not None
    assert prev["status"] == "SUCCEEDED"
    assert prev["size_bytes"] > 10_000
    assert Path(prev["local_file_path"]).exists()
