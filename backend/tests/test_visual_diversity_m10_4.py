from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_m10_4_visual_diversity_catalog_brief_bibles_gate_and_qa(client: TestClient) -> None:
    # 1. Verify catalog: 8 styles (13 fields each), 15 shot types, 11 asset categories, FREE_ONLY image providers
    cat_res = client.get("/api/v1/visual-engine/catalog")
    assert cat_res.status_code == 200
    cat = cat_res.json()
    assert len(cat["styles"]) == 8
    assert len(cat["shot_types"]) == 15
    assert len(cat["asset_categories"]) == 11
    assert cat["free_only_active"] is True
    assert any(p["provider"] == "LocalAssetProvider" and p["is_free"] for p in cat["image_providers"])
    assert any(p["provider"] == "GoogleImageProvider" and p["cost_tier"] == "PAID_DISABLED" for p in cat["image_providers"])

    # 2. Create project
    p = client.post(
        "/api/v1/projects",
        json={"title": "Test M10.4 Đa Dạng Thị Giác", "platform": "TIKTOK", "aspect_ratio": "9:16"},
    ).json()
    pid = p["id"]

    # 3. Verify PAID GoogleImageProvider is hard-blocked in FREE_ONLY mode (HTTP 403)
    blocked = client.post(
        f"/api/v1/visual-engine/projects/{pid}/keyframes/generate",
        json={
            "style_key": "CINEMATIC_2_5D_ILLUSTRATION",
            "shot_type": "DIAGONAL",
            "prompt": "Paid call should be blocked",
            "provider": "GoogleImageProvider",
            "num_candidates": 1,
            "confirm_paid_api": False,
        },
    )
    assert blocked.status_code == 403

    # 4. Create reusable Character Bible (11 fields) & Environment Bible (10 fields)
    cb = client.post(
        f"/api/v1/visual-engine/projects/{pid}/character-bible",
        json={
            "name": "Minh — Nhà Sáng Tạo Tương Lai",
            "character_identity": "Chàng trai trẻ 24 tuổi đeo tai nghe cyan",
            "clothing": "Áo khoác cam hiện đại",
            "art_style": "PREMIUM_3D_CARTOON",
            "is_reusable_library": True,
        },
    )
    assert cb.status_code == 201
    cb_id = cb.json()["id"]

    eb = client.post(
        f"/api/v1/visual-engine/projects/{pid}/environment-bible",
        json={
            "name": "Cầu Ánh Sáng Hoàng Hôn 2.5D",
            "location": "Đô thị trên cao lúc hoàng hôn vàng ấm",
            "time_of_day": "Hoàng hôn",
            "is_reusable_library": True,
        },
    )
    assert eb.status_code == 201
    eb_id = eb.json()["id"]

    # 5. Creative Director generates Visual Creative Brief + Approve with Look-Dev sanitization for Flat Vector
    br = client.post(
        f"/api/v1/visual-engine/projects/{pid}/creative-brief",
        json={
            "topic": "Showcase 3 phong cách thị giác",
            "script": "Cảnh 1 phẳng 2D\nCảnh 2 điện ảnh 2.5D\nCảnh 3 hoạt hình 3D cao cấp",
            "selected_style_key": "FLAT_VECTOR_2D",
            "character_bible_ids": [cb_id],
            "environment_bible_ids": [eb_id],
        },
    )
    assert br.status_code == 201
    brief_data = br.json()
    assert brief_data["approval_status"] == "DRAFT"
    # Vector clean mode must zero out grain & bloom!
    assert brief_data["look_dev"]["film_grain"] == 0.0
    assert brief_data["look_dev"]["bloom"] == 0.0

    appr = client.post(f"/api/v1/visual-engine/projects/{pid}/creative-briefs/{brief_data['id']}/approve")
    assert appr.status_code == 200
    assert appr.json()["approval_status"] == "APPROVED"

    # 6. Quality Gate check: building showcase with require_approved_keyframes=True MUST fail before approval!
    gate_fail = client.post(
        f"/api/v1/visual-engine/projects/{pid}/showcase/build",
        json={"require_approved_keyframes": True, "aspect_ratio": "9:16", "fps": 30},
    )
    assert gate_fail.status_code == 400

    # 7. Generate 3 candidates for EACH of the 3 distinct styles, compare, and approve 1 per style!
    for style_key, shot_type in [
        ("FLAT_VECTOR_2D", "HORIZONTAL_JOURNEY" if False else "WIDE_ESTABLISHING"),
        ("CINEMATIC_2_5D_ILLUSTRATION", "DIAGONAL"),
        ("PREMIUM_3D_CARTOON", "ORBIT"),
    ]:
        gen_c = client.post(
            f"/api/v1/visual-engine/projects/{pid}/keyframes/generate",
            json={
                "style_key": style_key,
                "shot_type": shot_type,
                "prompt": f"Original concept for {style_key}",
                "provider": "LocalAssetProvider",
                "num_candidates": 3,
                "aspect_ratio": "9:16",
                "character_bible_id": cb_id,
                "environment_bible_id": eb_id,
            },
        )
        assert gen_c.status_code == 201
        cmp = gen_c.json()
        assert len(cmp["candidates"]) >= 3
        assert len(cmp["differences_summary"]) >= 3
        # Pick the top candidate belonging to this style_key and approve it
        target = next(c for c in cmp["candidates"] if style_key.lower() in c["model"].lower())
        dec = client.post(
            f"/api/v1/visual-engine/projects/{pid}/keyframes/{target['id']}/decide",
            json={"decision": "APPROVE", "revision_note": "Đạt yêu cầu bố cục và tương phản"},
        )
        assert dec.status_code == 200
        assert dec.json()["status"] == "SELECTED"

    # 8. Now Quality Gate passes and builds 3 genuinely distinct renderers!
    built = client.post(
        f"/api/v1/visual-engine/projects/{pid}/showcase/build",
        json={"require_approved_keyframes": True, "aspect_ratio": "9:16", "fps": 30, "scene_duration_sec": 4.0},
    )
    assert built.status_code == 201
    comp = built.json()["composition"]
    renderers = [s["renderer"] for s in comp["scenes"]]
    assert renderers == ["FLAT_VECTOR_MV", "LAYERED_2_5D", "PREMIUM_3D_CARTOON"]

    # 9. Verify Shot Diversity Report & 11-Point Visual QA + Contact Sheet PNG
    div = client.get(f"/api/v1/visual-engine/projects/{pid}/shot-diversity-report").json()
    assert div["status"] == "PASS"
    assert div["unique_styles"] == 3
    assert div["unique_shot_types"] == 3
    assert div["consecutive_shot_repeats"] == 0

    qa = client.post(f"/api/v1/visual-engine/projects/{pid}/visual-qa").json()
    assert len(qa["checks"]) == 11
    assert qa["overall_status"] in ("PASS", "PASS_WITH_WARNINGS")
    assert qa["contact_sheet_path"] and Path(qa["contact_sheet_path"]).exists()


def test_app_wide_free_only_blocks_all_paid_media_providers() -> None:
    """Verify FREE_ONLY hard-blocks Gemini Image, Google Veo, and Gemini TTS even if an API key is present."""
    import pytest

    from app.providers.base import ProviderError
    from app.providers.gemini_image import GeminiImageProvider
    from app.providers.gemini_tts import GeminiTTSProvider
    from app.providers.google_veo import GoogleVeoVideoProvider

    with pytest.raises(ProviderError) as img_err:
        GeminiImageProvider(api_key="dummy-key-for-free-only-test")._build_client()
    assert img_err.value.code == "PAID_API_BLOCKED_FREE_ONLY"
    assert img_err.value.status_code == 403

    with pytest.raises(ProviderError) as veo_err:
        GoogleVeoVideoProvider(api_key="dummy-key-for-free-only-test")._build_client()
    assert veo_err.value.code == "PAID_API_BLOCKED_FREE_ONLY"
    assert veo_err.value.status_code == 403

    with pytest.raises(ProviderError) as tts_err:
        GeminiTTSProvider(api_key="dummy-key-for-free-only-test")._build_client()
    assert tts_err.value.code == "PAID_API_BLOCKED_FREE_ONLY"
    assert tts_err.value.status_code == 403
