from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw


def _make_solid_bg_character_png() -> bytes:
    """Create a 512x512 opaque PNG on pure white backdrop with a colored character circle in center."""
    img = Image.new("RGB", (512, 512), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse([160, 120, 352, 312], fill=(37, 99, 235), outline=(29, 30, 38), width=6)
    draw.rectangle([190, 312, 322, 460], fill=(250, 204, 21), outline=(29, 30, 38), width=6)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_free_creative_asset_import_metadata_svg_character_and_environment_gate(client: TestClient) -> None:
    # 1. Create a project + Character Bible + Environment Bible + Storyboard Scene
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Test Creative Asset Pipeline", "topic": "Nhân vật & Bối cảnh miễn phí"},
    ).json()
    project_id = proj["id"]

    char_bible = client.post(
        f"/api/v1/projects/{project_id}/bibles",
        json={
            "bible_type": "CHARACTER",
            "name": "Kỹ sư Minh",
            "description": "Nhân vật hướng dẫn thân thiện mặc áo xanh, đội mũ vàng.",
            "attributes_json": {"clothing": "blue work jacket", "hat": "yellow sun hat"},
        },
    ).json()

    env_bible = client.post(
        f"/api/v1/projects/{project_id}/bibles",
        json={
            "bible_type": "LOCATION",
            "name": "Vườn sinh thái thông minh",
            "description": "Khu vườn xanh có nhà kính và bể lọc sinh học.",
        },
    ).json()

    sb = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes",
        json={
            "title": "Cảnh mở đầu vườn sinh thái",
            "duration_sec": 8,
            "narration_text": "Khám phá khu vườn lọc nước tự nhiên.",
            "visual_description": "Toàn cảnh vườn sinh thái buổi hoàng hôn.",
        },
    )
    assert sb.status_code in (200, 201)
    ws0 = client.get(f"/api/v1/creative-assets/projects/{project_id}/workspace")
    assert ws0.status_code == 200
    ws0_data = ws0.json()
    assert ws0_data["free_only_policy"]["allow_paid_api_calls"] is False
    assert len(ws0_data["scenes"]) >= 1
    scene_id = ws0_data["scenes"][0]["id"]

    # Paid image provider must be rejected with HTTP 403
    paid_prompt = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/prompt",
        json={
            "provider_key": "gemini_image_api_paid",
            "asset_role": "CHARACTER",
            "subject_name": "Kỹ sư Minh",
        },
    )
    assert paid_prompt.status_code == 403

    # 2. Generate manual prompt for Google AI Studio (FREE_WEB_MANUAL) using Character Bible
    pr = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/prompt",
        json={
            "provider_key": "google_ai_studio_manual",
            "asset_role": "CHARACTER_SHEET",
            "subject_name": "Kỹ sư Minh",
            "description": "4 góc nhìn nhân vật hoạt hình 2D viền đậm",
            "aspect_ratio": "1:1",
            "bible_id": char_bible["id"],
        },
    )
    assert pr.status_code == 200
    pr_data = pr.json()
    assert pr_data["provider_category"] == "FREE_WEB_MANUAL"
    assert "Kỹ sư Minh" in pr_data["prompt_en"]
    assert pr_data["website_url"] == "https://aistudio.google.com/"

    # 3. Import external AI raster character image via drag-and-drop upload
    png_bytes = _make_solid_bg_character_png()
    imp = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/import",
        files={"file": ("minh_ai_sheet.png", png_bytes, "image/png")},
        data={
            "title": "Kỹ sư Minh — Reference Sheet (Gemini Web)",
            "asset_role": "CHARACTER_SHEET",
            "asset_origin": "IMPORTED_AI_IMAGE",
            "provider": "google_gemini_web_manual",
            "model": "Gemini Web (Google AI Pro)",
            "source_url": "https://gemini.google.com/",
            "original_prompt": pr_data["prompt_en"],
            "bible_id": char_bible["id"],
            "expression_tag": "FRIENDLY",
            "pose_tag": "TURNAROUND",
        },
    )
    assert imp.status_code == 200, imp.text
    imp_data = imp.json()
    assert imp_data["asset_origin"] == "IMPORTED_AI_IMAGE"
    assert "Ảnh AI" in imp_data["origin_badge_vi"]
    assert imp_data["provider_category"] == "SUBSCRIPTION_INCLUDED"
    assert imp_data["commercial_usage_status"] == "UNVERIFIED"  # NEVER auto-declared commercial
    assert imp_data["has_transparency"] is False
    assert imp_data["approval_status"] == "DRAFT"
    assert len(imp_data["qa_report"]["checks"]) == 6

    # 4. Run free local flood-fill background removal -> transparent RGBA PNG!
    nobg = client.post(
        f"/api/v1/creative-assets/{imp_data['id']}/remove-backdrop-free",
        json={"tolerance": 30},
    )
    assert nobg.status_code == 200, nobg.text
    nobg_data = nobg.json()
    assert nobg_data["has_transparency"] is True
    assert nobg_data["version_no"] == 2

    # 5. Create programmatic Inkscape-compatible SVG character -> clearly distinct from IMPORTED_AI_IMAGE!
    svg_char = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/svg-character",
        json={
            "bible_id": char_bible["id"],
            "title": "Kỹ sư Minh SVG",
            "shirt_color": "#2563EB",
            "hat_color": "#FACC15",
            "pose_tag": "POINTING",
            "expression_tag": "HAPPY",
        },
    )
    assert svg_char.status_code == 200, svg_char.text
    svg_data = svg_char.json()
    assert svg_data["asset_origin"] == "PROGRAMMATIC_SVG"
    assert "SVG" in svg_data["origin_badge_vi"]
    assert svg_data["svg_layers"]["inkscape_compatible"] is True
    assert len(svg_data["svg_layers"]["layers"]) >= 5

    # 6. Edit SVG colors -> creates version 2, then export transparent PNG!
    recolored = client.post(
        f"/api/v1/creative-assets/{svg_data['id']}/svg-edit-colors",
        json={"color_replacements": {"#2563EB": "#10B981"}},
    )
    assert recolored.status_code == 200
    recolored_data = recolored.json()
    assert recolored_data["version_no"] == 2
    assert "#10B981" in recolored_data["svg_layers"]["colors"]

    png_exp = client.post(
        f"/api/v1/creative-assets/{recolored_data['id']}/export-transparent-png",
        json={"width": 512, "height": 512},
    )
    assert png_exp.status_code == 200
    assert png_exp.json()["has_transparency"] is True
    assert png_exp.json()["mime_type"] == "image/png"

    # 7. Environment Studio: import SUNSET background -> blocked from scene binding until APPROVED!
    env_imp = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/import",
        files={"file": ("garden_sunset.png", png_bytes, "image/png")},
        data={
            "title": "Vườn sinh thái — Hoàng hôn",
            "asset_role": "ENVIRONMENT_BG",
            "asset_origin": "KRITA_RASTER",
            "provider": "krita_raster",
            "bible_id": env_bible["id"],
            "lighting_variant": "SUNSET",
            "aspect_ratio": "9:16",
        },
    ).json()

    blocked_bind = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/bind-environment",
        json={"creative_asset_id": env_imp["id"], "scene_id": scene_id},
    )
    assert blocked_bind.status_code == 400

    approved_env = client.patch(
        f"/api/v1/creative-assets/{env_imp['id']}",
        json={"approval_status": "APPROVED", "commercial_usage_status": "PERSONAL_ONLY"},
    )
    assert approved_env.status_code == 200
    assert approved_env.json()["approval_status"] == "APPROVED"

    ok_bind = client.post(
        f"/api/v1/creative-assets/projects/{project_id}/bind-environment",
        json={"creative_asset_id": env_imp["id"], "scene_id": scene_id},
    )
    assert ok_bind.status_code == 200
    assert ok_bind.json()["scene_id"] == scene_id
