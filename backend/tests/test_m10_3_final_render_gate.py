from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.models import MotionComposition, RenderOutput
from app.schemas.filmmaking import FlatVectorDualAspectRenderRequest
from app.services import flat_vector_mv_service, scene_review_service


def _create_flat_vector_project(client: TestClient) -> tuple[str, list[str]]:
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "M10.3 Final Render Gate Test",
            "topic": "Hành trình sáng tạo trong thành phố tương lai",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "audio_mode": "MUSIC_VIDEO",
        },
    )
    assert proj.status_code == 201, proj.text
    pid = proj.json()["id"]

    gen = client.post(
        f"/api/v1/projects/{pid}/flat-vector/generate-composition",
        json={
            "topic": "Hành trình sáng tạo trong thành phố tương lai",
            "aspect_ratio": "16:9",
            "fps": 30,
            "bpm": 120,
            "custom_sections": [
                {
                    "section_type": "INTRO",
                    "label": "MỞ ĐẦU",
                    "lines": ["Khởi hành chuyến tàu ý tưởng giữa bình minh rực sáng"],
                    "duration_sec": 4.0,
                    "color_key": "NAVY",
                    "layout": "HORIZONTAL_JOURNEY",
                    "typography_style": "WordReveal",
                    "transition": "SHAPE_CIRCLE_EXPAND",
                    "highlight_words": ["chuyến tàu", "ý tưởng"],
                },
                {
                    "section_type": "CHORUS",
                    "label": "ĐIỆP KHÚC",
                    "lines": ["Hành trình sáng tạo xuyên qua thành phố tương lai!"],
                    "duration_sec": 4.0,
                    "color_key": "ROYAL_BLUE",
                    "layout": "CHORUS_HIGHLIGHT",
                    "typography_style": "WordByWordHighlight",
                    "transition": "TYPOGRAPHY_ZOOM",
                    "highlight_words": ["Hành trình", "tương lai"],
                },
            ],
        },
    )
    assert gen.status_code == 201, gen.text
    scenes = gen.json()["composition"]["scenes"]
    return pid, [s["scene_id"] for s in scenes]


def _approve_all_scenes(client: TestClient, pid: str, scene_ids: list[str]) -> None:
    for sid in scene_ids:
        res = client.patch(
            f"/api/v1/projects/{pid}/filmmaking/scenes/{sid}/review",
            json={"review_status": "APPROVED"},
        )
        assert res.status_code == 200, res.text


def _assert_no_render_side_effects(temp_db_session, pid: str, called: list[str]) -> None:
    session, _factory = temp_db_session
    session.expire_all()
    assert called == [], f"Render process must NOT be invoked when gate fails: {called}"
    rows = session.query(RenderOutput).filter(RenderOutput.project_id == pid).all()
    assert rows == [], f"No RenderOutput rows should be created when gate fails: {rows}"


def test_case1_and_case5_pending_scene_blocks_both_ratios_with_zero_side_effects(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    called: list[str] = []

    def _spy_render(*args, **kwargs):
        called.append(kwargs["preset_key"])
        raise AssertionError("Renderer must not be called")

    monkeypatch.setattr(flat_vector_mv_service, "_render_single_flat_vector_variant", _spy_render)

    # Case 1: All scenes PENDING -> blocks both 16:9 and 9:16 (even with extra bypass keys in JSON)
    res_both = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "fps": 30,
            "render_preview_first": True,
            "render_horizontal_16_9": True,
            "render_vertical_9_16": True,
            "allow_unapproved_scenes": True,
            "skip_review": True,
            "force_approve": True,
        },
    )
    assert res_both.status_code == 400, res_both.text
    detail = res_both.json()["detail"]
    assert detail["code"] == "FINAL_RENDER_GATE_BLOCKED"
    assert len(detail["unapproved_scenes"]) == 2
    assert detail["requested_outputs"] == ["16:9", "9:16"]
    _assert_no_render_side_effects(temp_db_session, pid, called)

    # Case 5: Approve scene 1, leave scene 2 PENDING -> still blocks entire FINAL render
    assert (
        client.patch(
            f"/api/v1/projects/{pid}/filmmaking/scenes/{scene_ids[0]}/review",
            json={"review_status": "APPROVED"},
        ).status_code
        == 200
    )
    res_partial = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "fps": 30,
            "render_horizontal_16_9": True,
            "render_vertical_9_16": True,
        },
    )
    assert res_partial.status_code == 400, res_partial.text
    detail2 = res_partial.json()["detail"]
    assert [s["scene_id"] for s in detail2["unapproved_scenes"]] == [scene_ids[1]]
    _assert_no_render_side_effects(temp_db_session, pid, called)


def test_case2_missing_approved_fingerprint_blocks_final_render(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all_scenes(client, pid, scene_ids)

    session, _factory = temp_db_session
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None
    comp = dict(rec.composition_json)
    scenes = [dict(s) for s in comp["scenes"]]
    fv0 = dict(scenes[0]["flat_vector_scene"])
    fv0.pop("approvedFingerprint", None)
    scenes[0]["flat_vector_scene"] = fv0
    comp["scenes"] = scenes
    rec.composition_json = comp
    session.commit()

    called: list[str] = []
    monkeypatch.setattr(
        flat_vector_mv_service,
        "_render_single_flat_vector_variant",
        lambda *a, **kw: called.append(kw["preset_key"]),
    )

    res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res.status_code == 400, res.text
    detail = res.json()["detail"]
    assert [s["scene_id"] for s in detail["missing_fingerprint_scenes"]] == [scene_ids[0]]
    _assert_no_render_side_effects(temp_db_session, pid, called)


def test_case3_case6_case7_stale_or_wrong_fingerprint_and_lyrics_mutation_block_final_render(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all_scenes(client, pid, scene_ids)
    called: list[str] = []
    monkeypatch.setattr(
        flat_vector_mv_service,
        "_render_single_flat_vector_variant",
        lambda *a, **kw: called.append(kw["preset_key"]),
    )

    session, _factory = temp_db_session
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None

    # Case 3: Wrong/forged fingerprint
    comp = dict(rec.composition_json)
    scenes = [dict(s) for s in comp["scenes"]]
    fv0 = dict(scenes[0]["flat_vector_scene"])
    fv0["approvedFingerprint"] = "0" * 64
    scenes[0]["flat_vector_scene"] = fv0
    comp["scenes"] = scenes
    rec.composition_json = comp
    session.commit()

    res_wrong = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res_wrong.status_code == 400, res_wrong.text
    assert [s["scene_id"] for s in res_wrong.json()["detail"]["mismatched_fingerprint_scenes"]] == [
        scene_ids[0]
    ]
    _assert_no_render_side_effects(temp_db_session, pid, called)

    # Case 6: Scene edited after approval via PUT /remotion
    _approve_all_scenes(client, pid, scene_ids)
    ws = client.get(f"/api/v1/projects/{pid}/remotion").json()["composition_record"]
    comp_edit = ws["composition"]
    comp_edit["scenes"][1]["flat_vector_scene"]["colorKey"] = "ORANGE"
    assert (
        client.put(
            f"/api/v1/projects/{pid}/remotion",
            json={
                "production_mode": ws["production_mode"],
                "aspect_ratio": ws["aspect_ratio"],
                "fps": ws["fps"],
                "composition": comp_edit,
            },
        ).status_code
        == 200
    )
    res_edited = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res_edited.status_code == 400, res_edited.text
    assert [s["scene_id"] for s in res_edited.json()["detail"]["unapproved_scenes"]] == [scene_ids[1]]
    _assert_no_render_side_effects(temp_db_session, pid, called)

    # Case 7: music_sync.lyrics_cues mutated directly after approval -> stale fingerprint blocks final
    _approve_all_scenes(client, pid, scene_ids)
    session.expire_all()
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None
    comp2 = dict(rec.composition_json)
    ms = dict(comp2["music_sync"])
    cues = [dict(c) for c in ms["lyrics_cues"]]
    cues[0]["text"] = "Lời bài hát bị thay đổi sau duyệt!"
    ms["lyrics_cues"] = cues
    comp2["music_sync"] = ms
    rec.composition_json = comp2
    session.commit()

    res_lyrics = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res_lyrics.status_code == 400, res_lyrics.text
    assert len(res_lyrics.json()["detail"]["mismatched_fingerprint_scenes"]) == 2
    _assert_no_render_side_effects(temp_db_session, pid, called)


def test_case4_empty_scenes_and_missing_composition_block_final_render(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    # Missing composition must NOT auto-generate for FINAL render
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "No Composition Test",
            "platform": "YOUTUBE",
            "aspect_ratio": "16:9",
            "audio_mode": "MUSIC_VIDEO",
        },
    ).json()
    pid_empty = proj["id"]
    called: list[str] = []
    monkeypatch.setattr(
        flat_vector_mv_service,
        "_render_single_flat_vector_variant",
        lambda *a, **kw: called.append(kw["preset_key"]),
    )
    res_no_comp = client.post(
        f"/api/v1/projects/{pid_empty}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res_no_comp.status_code == 400, res_no_comp.text
    assert res_no_comp.json()["detail"]["composition_errors"]
    _assert_no_render_side_effects(temp_db_session, pid_empty, called)

    # Composition with empty scenes list
    pid, _scene_ids = _create_flat_vector_project(client)
    session, _factory = temp_db_session
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None
    comp = dict(rec.composition_json)
    comp["scenes"] = []
    rec.composition_json = comp
    session.commit()

    res_empty_scenes = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res_empty_scenes.status_code == 400, res_empty_scenes.text
    assert res_empty_scenes.json()["detail"]["composition_errors"]
    _assert_no_render_side_effects(temp_db_session, pid, called)


def test_case8_unapproved_caption_track_blocks_final_render_when_captions_enabled(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all_scenes(client, pid, scene_ids)

    # Create DRAFT CaptionTrack and enable caption_overlay on the composition
    cap = client.post(
        f"/api/v1/projects/{pid}/captions/build",
        json={"transcript_text": "Khởi hành chuyến tàu ý tưởng.", "total_duration_sec": 8},
    )
    assert cap.status_code == 201, cap.text

    session, _factory = temp_db_session
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None
    comp = dict(rec.composition_json)
    comp["caption_overlay"] = {"enabled": True, "groups": []}
    rec.composition_json = comp
    session.commit()

    called: list[str] = []
    monkeypatch.setattr(
        flat_vector_mv_service,
        "_render_single_flat_vector_variant",
        lambda *a, **kw: called.append(kw["preset_key"]),
    )

    res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res.status_code == 400, res.text
    detail = res.json()["detail"]
    assert detail["caption_errors"]
    assert "proofread_status=APPROVED" in detail["caption_errors"][0]
    _assert_no_render_side_effects(temp_db_session, pid, called)


def test_case9_case10_approved_allows_final_and_preview_allowed_before_approval(
    client: TestClient, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    called: list[str] = []

    def _fake_render(*args, **kwargs):
        called.append(kwargs["preset_key"])
        raise RuntimeError(f"STOP_AT_{kwargs['preset_key']}")

    monkeypatch.setattr(flat_vector_mv_service, "_render_single_flat_vector_variant", _fake_render)

    # Case 10: PREVIEW_540P works when scenes are still PENDING
    prev_res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "fps": 15,
            "render_preview_first": True,
            "render_horizontal_16_9": False,
            "render_vertical_9_16": False,
        },
    )
    assert prev_res.status_code == 503, prev_res.text
    assert "STOP_AT_FV_PREVIEW_16x9_540P" in prev_res.json()["detail"]
    assert called == ["FV_PREVIEW_16x9_540P"]

    # Case 9: After approving all scenes, FINAL render passes gate and reaches renderer
    called.clear()
    _approve_all_scenes(client, pid, scene_ids)
    final_res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "fps": 30,
            "render_preview_first": False,
            "render_horizontal_16_9": True,
            "render_vertical_9_16": True,
        },
    )
    assert final_res.status_code == 503, final_res.text
    assert "STOP_AT_FV_MV_16x9_1080P_30FPS" in final_res.json()["detail"]
    assert called == ["FV_MV_16x9_1080P_30FPS"]


def test_case11_and_case12_direct_service_call_and_dual_aspect_preflight_cannot_bypass_gate(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    session, _factory = temp_db_session
    called: list[str] = []
    monkeypatch.setattr(
        flat_vector_mv_service,
        "_render_single_flat_vector_variant",
        lambda *a, **kw: called.append(kw["preset_key"]),
    )

    # Case 11: Calling service directly in Python (bypassing FastAPI router) still enforces Gate
    with pytest.raises(scene_review_service.FinalRenderGateError) as exc_info:
        flat_vector_mv_service.render_flat_vector_dual_aspect(
            session,
            pid,
            FlatVectorDualAspectRenderRequest(
                fps=30,
                render_horizontal_16_9=True,
                render_vertical_9_16=True,
            ),
        )
    assert exc_info.value.detail["code"] == "FINAL_RENDER_GATE_BLOCKED"
    assert len(exc_info.value.detail["unapproved_scenes"]) == 2
    _assert_no_render_side_effects(temp_db_session, pid, called)

    # Also verify POST /remotion/render cannot bypass Gate for FLAT_VECTOR_MUSIC_VIDEO final
    remotion_bypass = client.post(
        f"/api/v1/projects/{pid}/remotion/render",
        json={
            "aspect_ratio": "16:9",
            "fps": 30,
            "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
            "preview_mode": False,
        },
    )
    assert remotion_bypass.status_code == 400, remotion_bypass.text
    _assert_no_render_side_effects(temp_db_session, pid, called)

    # Case 12: Preflight validates BOTH 16:9 and 9:16 BEFORE starting the first render
    _approve_all_scenes(client, pid, scene_ids)
    original_adapt = flat_vector_mv_service.adapt_flat_vector_composition_aspect

    def _fail_vertical_preflight(comp, target_aspect, w, h, fps):
        if target_aspect == "9:16":
            return comp.model_copy(update={"width": 0, "height": 0, "scenes": []})
        return original_adapt(comp, target_aspect, w, h, fps)

    monkeypatch.setattr(
        flat_vector_mv_service,
        "adapt_flat_vector_composition_aspect",
        _fail_vertical_preflight,
    )
    res_preflight = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={
            "fps": 30,
            "render_horizontal_16_9": True,
            "render_vertical_9_16": True,
        },
    )
    assert res_preflight.status_code == 400, res_preflight.text
    assert any("9:16" in err for err in res_preflight.json()["detail"]["composition_errors"])
    # Crucial: 16:9 was NEVER started because 9:16 preflight failed first!
    _assert_no_render_side_effects(temp_db_session, pid, called)
