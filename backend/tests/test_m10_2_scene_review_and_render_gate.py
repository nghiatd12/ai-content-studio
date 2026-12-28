from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import MotionComposition
from app.services import caption_engine_service


def _create_project_with_two_scenes(client: TestClient) -> tuple[str, list[str]]:
    project_resp = client.post(
        "/api/v1/projects",
        json={
            "title": "M10.2 Scene Review & Gate Test",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "audio_mode": "NARRATION",
        },
    )
    assert project_resp.status_code == 201, project_resp.text
    project_id = project_resp.json()["id"]

    s1 = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes",
        json={
            "title": "Cảnh mở đầu",
            "duration_sec": 4,
            "narration_text": "Đêm khuya, tiếng gõ vang lên.",
            "visual_description": "Hành lang tối với ánh đèn mờ.",
        },
    )
    assert s1.status_code in (200, 201), s1.text
    s2 = client.post(
        f"/api/v1/projects/{project_id}/storyboard/scenes",
        json={
            "title": "Cảnh cao trào",
            "duration_sec": 4,
            "narration_text": "Cánh cửa khẽ hé mở.",
            "visual_description": "Cận cảnh tay nắm cửa rung nhẹ.",
        },
    )
    assert s2.status_code in (200, 201), s2.text

    audit = client.post(f"/api/v1/projects/{project_id}/filmmaking/storyboard-audit")
    assert audit.status_code == 200, audit.text
    scene_ids = [item["scene_id"] for item in audit.json()["scene_scores"]]
    assert len(scene_ids) >= 2
    return project_id, scene_ids


def test_remotion_workspace_exposes_caption_overlay_preview_with_style_and_line_breaks(
    client: TestClient,
) -> None:
    project_id, _scene_ids = _create_project_with_two_scenes(client)
    build_resp = client.post(
        f"/api/v1/projects/{project_id}/captions/build",
        json={
            "transcript_text": "Đêm khuya, tiếng gõ vang lên.",
            "total_duration_sec": 4,
        },
    )
    assert build_resp.status_code == 201, build_resp.text

    update_resp = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={
            "groups": [
                {
                    "group_index": 1,
                    "start_sec": 0.25,
                    "end_sec": 3.5,
                    "text": "Đêm khuya, tiếng gõ vang lên.",
                    "words": [
                        {"word": "Đêm", "start_sec": 0.25, "end_sec": 0.7},
                        {"word": "khuya,", "start_sec": 0.7, "end_sec": 1.2},
                        {"word": "tiếng", "start_sec": 1.2, "end_sec": 1.8},
                        {"word": "gõ", "start_sec": 1.8, "end_sec": 2.3},
                        {"word": "vang", "start_sec": 2.3, "end_sec": 2.9},
                        {"word": "lên.", "start_sec": 2.9, "end_sec": 3.5},
                    ],
                    "line_break_after": [1],
                }
            ],
            "style": {
                "position": "LOWER_THIRD",
                "font_family": "SYSTEM_SANS",
                "font_size": 54,
                "max_chars_per_line": 24,
                "max_lines": 2,
                "entry_effect": "SLIDE_UP",
            },
        },
    )
    assert update_resp.status_code == 200, update_resp.text

    workspace = client.get(f"/api/v1/projects/{project_id}/remotion")
    assert workspace.status_code == 200, workspace.text
    overlay = workspace.json()["composition_record"]["composition"]["caption_overlay"]
    assert overlay is not None
    assert overlay["enabled"] is True
    assert overlay["style"]["position"] == "LOWER_THIRD"
    assert overlay["style"]["font_family"] == "SYSTEM_SANS"
    assert overlay["style"]["entry_effect"] == "SLIDE_UP"
    assert overlay["groups"][0]["line_break_after"] == [1]


def test_scene_review_edit_invalidates_existing_approval_and_blocks_atomic_reapprove(
    client: TestClient,
) -> None:
    project_id, scene_ids = _create_project_with_two_scenes(client)
    scene_id = scene_ids[0]

    approve = client.patch(
        f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_id}/review",
        json={"review_status": "APPROVED"},
    )
    assert approve.status_code == 200, approve.text
    assert approve.json()["review_status"] == "APPROVED"

    # Trying to edit and keep APPROVED in one call must be rejected
    atomic_bypass = client.patch(
        f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_id}/review",
        json={
            "camera_shot_type": "CLOSE_UP",
            "review_status": "APPROVED",
        },
    )
    assert atomic_bypass.status_code == 400, atomic_bypass.text

    # Editing action_summary on an APPROVED scene invalidates approval to PENDING
    edited = client.patch(
        f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_id}/review",
        json={"action_summary": "Nhân vật dừng lại lắng nghe tiếng gõ cửa."},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["review_status"] == "PENDING"
    assert edited.json()["approval_invalidated"] is True


def test_composition_save_invalidates_only_modified_approved_scene(client: TestClient) -> None:
    project_id, scene_ids = _create_project_with_two_scenes(client)
    for sid in scene_ids:
        res = client.patch(
            f"/api/v1/projects/{project_id}/filmmaking/scenes/{sid}/review",
            json={"review_status": "APPROVED"},
        )
        assert res.status_code == 200, res.text

    ws = client.get(f"/api/v1/projects/{project_id}/remotion")
    assert ws.status_code == 200
    rec = ws.json()["composition_record"]
    comp = rec["composition"]
    # Modify ONLY scene 1's title; leave scene 2 untouched
    comp["scenes"][0]["title"] = "Cảnh mở đầu (đã chỉnh sửa)"

    saved = client.put(
        f"/api/v1/projects/{project_id}/remotion",
        json={
            "production_mode": rec["production_mode"],
            "aspect_ratio": rec["aspect_ratio"],
            "fps": rec["fps"],
            "composition": comp,
        },
    )
    assert saved.status_code == 200, saved.text
    scenes_after = saved.json()["composition"]["scenes"]
    assert scenes_after[0]["three_scene"]["reviewStatus"] == "PENDING"
    assert scenes_after[1]["three_scene"]["reviewStatus"] == "APPROVED"


def test_final_render_gate_cannot_be_bypassed_by_allow_unapproved_scenes_or_pending_or_needs_revision(
    client: TestClient, monkeypatch
) -> None:
    project_id, scene_ids = _create_project_with_two_scenes(client)

    # 1. PENDING scenes blocked on final preset EVEN IF allow_unapproved_scenes=True is sent
    for preset in ("TIKTOK_1080P", "YOUTUBE_1080P"):
        blocked_pending = client.post(
            f"/api/v1/projects/{project_id}/filmmaking/dual-render",
            json={
                "preset_key": preset,
                "fps": 30,
                "render_clean_master": True,
                "render_captioned_final": False,
                "allow_unapproved_scenes": True,
            },
        )
        assert blocked_pending.status_code == 400, blocked_pending.text
        assert "phân cảnh chưa được duyệt hợp lệ" in blocked_pending.json()["detail"]

    # 2. NEEDS_REVISION scene blocked on final preset even when other scenes are APPROVED
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_ids[0]}/review",
            json={"review_status": "APPROVED"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_ids[1]}/review",
            json={"review_status": "NEEDS_REVISION"},
        ).status_code
        == 200
    )
    blocked_needs_rev = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "TIKTOK_1080P",
            "fps": 30,
            "render_clean_master": True,
            "render_captioned_final": False,
            "allow_unapproved_scenes": True,
        },
    )
    assert blocked_needs_rev.status_code == 400, blocked_needs_rev.text
    assert "phân cảnh chưa được duyệt hợp lệ" in blocked_needs_rev.json()["detail"]

    # 3. PREVIEW_540P STILL works when scenes are unapproved (PENDING / NEEDS_REVISION)
    preview_called: list[str] = []

    def _fake_preview_render(*args, **kwargs):
        preview_called.append(kwargs["preset_key"])
        raise RuntimeError("PREVIEW_REACHED_RENDERER")

    monkeypatch.setattr(caption_engine_service, "_run_single_remotion_variant", _fake_preview_render)
    preview_resp = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "PREVIEW_540P",
            "fps": 15,
            "render_clean_master": True,
            "render_captioned_final": False,
        },
    )
    assert preview_resp.status_code == 503, preview_resp.text
    assert "PREVIEW_REACHED_RENDERER" in preview_resp.json()["detail"]
    assert preview_called == ["PREVIEW_540P"]


def test_final_render_gate_blocks_stale_approval_and_unproofread_captions_without_bypass(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    project_id, scene_ids = _create_project_with_two_scenes(client)

    # Approve all scenes
    for sid in scene_ids:
        res = client.patch(
            f"/api/v1/projects/{project_id}/filmmaking/scenes/{sid}/review",
            json={"review_status": "APPROVED"},
        )
        assert res.status_code == 200, res.text

    # 1. Final captioned render blocked when captions are missing or DRAFT — even with allow_unproofread_captions=True
    blocked_no_caps = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "TIKTOK_1080P",
            "fps": 30,
            "render_clean_master": False,
            "render_captioned_final": True,
            "allow_unproofread_captions": True,
        },
    )
    assert blocked_no_caps.status_code == 400, blocked_no_caps.text
    assert "proofread_status=APPROVED" in blocked_no_caps.json()["detail"]

    cap_build = client.post(
        f"/api/v1/projects/{project_id}/captions/build",
        json={
            "transcript_text": "Đêm khuya, tiếng gõ vang lên.",
            "total_duration_sec": 8,
        },
    )
    assert cap_build.status_code == 201, cap_build.text

    blocked_draft_caps = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "TIKTOK_1080P",
            "fps": 30,
            "render_clean_master": False,
            "render_captioned_final": True,
            "allow_unproofread_captions": True,
        },
    )
    assert blocked_draft_caps.status_code == 400, blocked_draft_caps.text
    assert "proofread_status=APPROVED" in blocked_draft_caps.json()["detail"]

    # Approve captions
    assert (
        client.put(f"/api/v1/projects/{project_id}/captions", json={"approve_proofread": True}).status_code
        == 200
    )

    # 2. Stale approval (content mutated after approval without re-approving) must be blocked!
    session, _factory = temp_db_session
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == project_id).first()
    assert rec is not None
    mutated = dict(rec.composition_json)
    mutated_scenes = [dict(s) for s in mutated["scenes"]]
    mutated_scenes[0]["narration_text"] = "Nội dung bị sửa sau khi đã duyệt!"
    mutated["scenes"] = mutated_scenes
    rec.composition_json = mutated
    session.commit()

    blocked_stale = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "TIKTOK_1080P",
            "fps": 30,
            "render_clean_master": True,
            "render_captioned_final": True,
        },
    )
    assert blocked_stale.status_code == 400, blocked_stale.text
    assert "phân cảnh chưa được duyệt hợp lệ" in blocked_stale.json()["detail"]

    # 3. Re-approve scene 1 -> fresh fingerprint matches -> gate passes cleanly
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}/filmmaking/scenes/{scene_ids[0]}/review",
            json={"review_status": "APPROVED"},
        ).status_code
        == 200
    )

    called_variants: list[str] = []

    def _fake_render(*args, **kwargs):
        called_variants.append(kwargs["caption_variant"])
        raise RuntimeError("STOP_AFTER_GATE_PASSED")

    monkeypatch.setattr(caption_engine_service, "_run_single_remotion_variant", _fake_render)
    passed_gate = client.post(
        f"/api/v1/projects/{project_id}/filmmaking/dual-render",
        json={
            "preset_key": "TIKTOK_1080P",
            "fps": 30,
            "render_clean_master": True,
            "render_captioned_final": True,
        },
    )
    assert passed_gate.status_code == 503, passed_gate.text
    assert "STOP_AFTER_GATE_PASSED" in passed_gate.json()["detail"]
    assert called_variants == ["CLEAN_MASTER"]
