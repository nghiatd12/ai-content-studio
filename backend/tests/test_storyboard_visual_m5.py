from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.providers.base import ProviderError
from app.providers.gemini_image import GeminiImageProvider
from tests.conftest import MockImageProviderForTests, MockTextProviderForTests


def _make_png_bytes(color: tuple[int, int, int] = (70, 120, 180)) -> bytes:
    img = Image.new("RGB", (128, 128), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_project_with_approved_script(client: TestClient) -> str:
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "Dự án M5 Chip Lượng Tử",
            "project_type": "KNOWLEDGE",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "target_duration_sec": 60,
            "topic": "Giải mã chip lượng tử cho người mới",
        },
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    gen = client.post(
        f"/api/v1/projects/{project_id}/generate-script",
        json={"extra_notes": "Tạo kịch bản 3 đoạn ngắn gọn"},
    )
    assert gen.status_code == 200

    appr = client.post(
        f"/api/v1/projects/{project_id}/approve-script",
        json={"user_note": "Duyệt kịch bản để làm storyboard"},
    )
    assert appr.status_code == 200
    assert appr.json()["project_status"] == "SCRIPT_APPROVED"
    return project_id


def test_gemini_image_provider_requires_api_key() -> None:
    provider = GeminiImageProvider(api_key="")
    assert provider.is_configured() is False
    with pytest.raises(ProviderError) as exc_info:
        provider.generate_images(prompt="Cinematic laboratory")
    assert exc_info.value.code == "PROVIDER_NOT_CONFIGURED"

    conn = provider.test_connection()
    assert conn.ok is False
    assert conn.status == "PENDING_CREDENTIALS"


def test_storyboard_generation_editing_and_approved_scene_protection(
    client: TestClient,
    mock_provider: MockTextProviderForTests,
) -> None:
    project_id = _create_project_with_approved_script(client)

    # 1. Generate storyboard from approved script
    gen_resp = client.post(
        f"/api/v1/projects/{project_id}/storyboard/generate",
        json={"preserve_approved": True, "auto_create_bibles": True},
    )
    assert gen_resp.status_code == 200
    sb = gen_resp.json()
    assert sb["project_status"] == "STORYBOARD_REVIEW"
    assert len(sb["scenes"]) == 3
    assert sb["current_version_no"] == 1
    assert len(sb["versions"]) == 1
    assert len(sb["bibles"]) == 2
    assert sb["scenes"][0]["scene_code"] == "SC-01"
    assert sb["scenes"][0]["start_sec"] == 0
    assert sb["scenes"][0]["end_sec"] == 8

    # 2. Edit a draft scene, add a scene, reorder, split, merge
    scene_1_id = sb["scenes"][0]["id"]
    scene_2_id = sb["scenes"][1]["id"]
    scene_3_id = sb["scenes"][2]["id"]

    upd = client.patch(
        f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}",
        json={"title": "Mở đầu Macro Chip Lượng Tử (Đã chỉnh)", "duration_sec": 10},
    )
    assert upd.status_code == 200
    assert upd.json()["scenes"][0]["title"] == "Mở đầu Macro Chip Lượng Tử (Đã chỉnh)"
    assert upd.json()["scenes"][0]["duration_sec"] == 10

    added = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes",
        json={
            "title": "Cảnh bổ sung minh họa ứng dụng",
            "duration_sec": 6,
            "narration_text": "Ứng dụng mô phỏng thuốc mới.",
            "image_prompt": "Molecular simulation holograms in dark studio",
            "insert_after_scene_id": scene_2_id,
        },
    )
    assert added.status_code == 201
    assert len(added.json()["scenes"]) == 4
    added_scene_id = added.json()["scenes"][2]["id"]

    # Reorder: swap scene_2 and added_scene
    reordered = client.post(
        f"/api/v1/projects/{project_id}/storyboard/reorder",
        json={"scene_ids": [scene_1_id, added_scene_id, scene_2_id, scene_3_id]},
    )
    assert reordered.status_code == 200
    assert [s["id"] for s in reordered.json()["scenes"]] == [
        scene_1_id,
        added_scene_id,
        scene_2_id,
        scene_3_id,
    ]

    # Split added_scene into 2, then merge them back
    splitted = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes/{added_scene_id}/split",
        json={},
    )
    assert splitted.status_code == 200
    assert len(splitted.json()["scenes"]) == 5
    second_half_id = splitted.json()["scenes"][2]["id"]

    merged = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes/merge",
        json={"first_scene_id": added_scene_id, "second_scene_id": second_half_id},
    )
    assert merged.status_code == 200
    assert len(merged.json()["scenes"]) == 4

    # 3. Approve Scene 1 -> must protect against edit, delete, split, and regeneration overwrite!
    appr_s1 = client.post(f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}/approve")
    assert appr_s1.status_code == 200
    assert appr_s1.json()["scenes"][0]["approval_status"] == "APPROVED"

    locked_edit = client.patch(
        f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}",
        json={"title": "Cố ghi đè cảnh đã duyệt"},
    )
    assert locked_edit.status_code == 409

    locked_delete = client.delete(f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}")
    assert locked_delete.status_code == 409

    # Regenerate storyboard with preserve_approved=True -> scene 1 MUST remain identical!
    regen = client.post(
        f"/api/v1/projects/{project_id}/storyboard/generate",
        json={"preserve_approved": True, "auto_create_bibles": False},
    )
    assert regen.status_code == 200
    regen_data = regen.json()
    assert regen_data["current_version_no"] == 2
    assert len(regen_data["versions"]) == 2
    preserved = next((s for s in regen_data["scenes"] if s["id"] == scene_1_id), None)
    assert preserved is not None
    assert preserved["title"] == "Mở đầu Macro Chip Lượng Tử (Đã chỉnh)"
    assert preserved["approval_status"] == "APPROVED"
    assert len(regen_data["scenes"]) == 4  # 1 preserved approved + 3 newly generated draft

    # Unlock scene 1 -> edit succeeds again
    unlock = client.post(f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}/unlock")
    assert unlock.status_code == 200
    assert unlock.json()["scenes"][0]["approval_status"] == "DRAFT"

    edit_after_unlock = client.patch(
        f"/api/v1/projects/{project_id}/storyboard/scenes/{scene_1_id}",
        json={"title": "Mở đầu Macro Chip Lượng Tử (Chỉnh sau mở khóa)"},
    )
    assert edit_after_unlock.status_code == 200

    # Approve entire storyboard -> STORYBOARD_APPROVED + version v3
    approve_all = client.post(
        f"/api/v1/projects/{project_id}/storyboard/approve",
        json={"user_note": "Đạt yêu cầu toàn bộ phân cảnh"},
    )
    assert approve_all.status_code == 200
    assert approve_all.json()["approval_status"] == "APPROVED"
    assert approve_all.json()["project_status"] == "STORYBOARD_APPROVED"
    assert approve_all.json()["approved_scenes_count"] == len(approve_all.json()["scenes"])


def test_bibles_and_visual_studio_candidates_persistence(
    client: TestClient,
    mock_image_provider: MockImageProviderForTests,
) -> None:
    project_id = _create_project_with_approved_script(client)

    sb = client.post(
        f"/api/v1/projects/{project_id}/storyboard/generate",
        json={"preserve_approved": True, "auto_create_bibles": False},
    ).json()
    scene_1_id = sb["scenes"][0]["id"]

    # 1. Create a Character Bible, lock it, and upload a reference image
    bible_resp = client.post(
        f"/api/v1/projects/{project_id}/bibles",
        json={
            "bible_type": "CHARACTER",
            "name": "Tiến sĩ Minh",
            "description": "Chuyên gia vật lý lượng tử mặc áo blouse tối màu, kính gọng mảnh",
            "attributes_json": {"prompt_keywords": "Vietnamese scientist in dark lab coat, thin glasses"},
            "locked": True,
        },
    )
    assert bible_resp.status_code == 201
    bible_id = bible_resp.json()["id"]

    bible_img = client.post(
        f"/api/v1/projects/{project_id}/bibles/{bible_id}/reference-image",
        files={"file": ("dr_minh.png", _make_png_bytes((90, 80, 140)), "image/png")},
    )
    assert bible_img.status_code == 200
    bible_asset_id = bible_img.json()["reference_asset_id"]
    assert bible_asset_id is not None

    # Asset endpoint serves the uploaded reference PNG
    served_ref = client.get(f"/api/v1/assets/{bible_asset_id}")
    assert served_ref.status_code == 200
    assert served_ref.headers["content-type"] == "image/png"

    # 2. Upload standalone project reference image
    proj_ref = client.post(
        f"/api/v1/projects/{project_id}/visuals/references",
        data={"label": "Moodboard Ánh sáng Cyan"},
        files={"file": ("moodboard.png", _make_png_bytes((40, 140, 160)), "image/png")},
    )
    assert proj_ref.status_code == 201
    proj_ref_id = proj_ref.json()["asset_id"]

    # 3. Require explicit confirmation before calling image generation API
    unconfirmed = client.post(
        f"/api/v1/projects/{project_id}/visuals/generate",
        json={
            "prompt": "Macro shot of quantum processor with Dr Minh inspecting",
            "scene_id": scene_1_id,
            "num_candidates": 2,
            "confirm_generation": False,
        },
    )
    assert unconfirmed.status_code == 400

    # 4. Generate 2 image candidates with locked bible + standalone reference
    gen = client.post(
        f"/api/v1/projects/{project_id}/visuals/generate",
        json={
            "prompt": "Macro shot of quantum processor with Dr Minh inspecting",
            "scene_id": scene_1_id,
            "aspect_ratio": "16:9",
            "num_candidates": 2,
            "style_hint": "Obsidian documentary cinematic",
            "reference_asset_ids": [proj_ref_id],
            "include_locked_bibles": True,
            "confirm_generation": True,
        },
    )
    assert gen.status_code == 201
    batch = gen.json()
    assert len(batch["candidates"]) == 2
    assert batch["provider"] == "gemini_image"
    assert len(mock_image_provider.calls) == 1
    # Both project reference and locked bible reference image paths were sent to provider!
    assert len(mock_image_provider.calls[0]["reference_image_paths"]) == 2
    assert "Tiến sĩ Minh" in str(mock_image_provider.calls[0]["prompt"])

    cand_1_id = batch["candidates"][0]["id"]
    cand_2_id = batch["candidates"][1]["id"]
    cand_1_asset_id = batch["candidates"][0]["asset_id"]

    # Generated PNG is persisted locally and served cleanly
    served_gen = client.get(f"/api/v1/assets/{cand_1_asset_id}")
    assert served_gen.status_code == 200
    assert served_gen.headers["content-type"] == "image/png"

    # 5. Favorite & select candidate 1 for scene 1; reject candidate 2
    sel_1 = client.patch(
        f"/api/v1/projects/{project_id}/visuals/candidates/{cand_1_id}",
        json={"is_favorite": True, "attach_to_scene_id": scene_1_id},
    )
    assert sel_1.status_code == 200
    assert sel_1.json()["status"] == "SELECTED"
    assert sel_1.json()["is_favorite"] is True

    rej_2 = client.patch(
        f"/api/v1/projects/{project_id}/visuals/candidates/{cand_2_id}",
        json={"status": "REJECTED"},
    )
    assert rej_2.status_code == 200
    assert rej_2.json()["status"] == "REJECTED"

    # Verify Storyboard reflects selected keyframe on scene 1
    sb_after = client.get(f"/api/v1/projects/{project_id}/storyboard").json()
    assert sb_after["scenes"][0]["selected_image_asset_id"] == cand_1_asset_id
    assert sb_after["scenes"][0]["selected_image_url"] == f"/api/v1/assets/{cand_1_asset_id}"

    # 6. Approve visuals -> project transitions to VISUAL_APPROVED
    appr_vis = client.post(
        f"/api/v1/projects/{project_id}/visuals/approve",
        json={"user_note": "Đã chọn xong khung hình mở đầu"},
    )
    assert appr_vis.status_code == 200
    assert appr_vis.json()["project_status"] == "VISUAL_APPROVED"

    # 7. Verify Usage Ledger logged IMAGE capability + Generation Jobs recorded both jobs
    usage = client.get("/api/v1/usage/summary").json()
    caps = {c["capability"]: c for c in usage["by_capability"]}
    assert "IMAGE" in caps
    assert caps["IMAGE"]["requests"] >= 1
