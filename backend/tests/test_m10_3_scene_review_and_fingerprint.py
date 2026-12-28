from __future__ import annotations

from fastapi.testclient import TestClient

from app.models import MotionComposition
from app.schemas.remotion import MotionCompositionPayload
from app.services import scene_review_service


def _create_flat_vector_project(client: TestClient) -> tuple[str, list[str]]:
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "M10.3 Flat Vector Checkpoint 1 Test",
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


def test_flat_vector_scene_review_preserves_renderer_and_computes_fingerprint(
    client: TestClient,
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)

    for sid in scene_ids:
        rev = client.patch(
            f"/api/v1/projects/{pid}/filmmaking/scenes/{sid}/review",
            json={"review_status": "APPROVED"},
        )
        assert rev.status_code == 200, rev.text
        data = rev.json()
        assert data["renderer"] == "FLAT_VECTOR_MV"
        assert data["review_status"] == "APPROVED"

    ws = client.get(f"/api/v1/projects/{pid}/remotion")
    assert ws.status_code == 200, ws.text
    comp = MotionCompositionPayload.model_validate(ws.json()["composition_record"]["composition"])
    for sc in comp.scenes:
        assert sc.renderer == "FLAT_VECTOR_MV"
        assert sc.three_scene is None
        assert isinstance(sc.flat_vector_scene, dict)
        assert sc.flat_vector_scene["reviewStatus"] == "APPROVED"
        assert sc.flat_vector_scene["approvedFingerprint"] == scene_review_service.compute_scene_approval_fingerprint(
            sc, comp
        )

    # Gate passes when all scenes approved with valid fingerprint
    ok, unapproved = scene_review_service.evaluate_scene_review_gate(comp)
    assert ok is True
    assert unapproved == []

    # Review metadata must NOT affect fingerprint
    fp_before = scene_review_service.compute_scene_approval_fingerprint(comp.scenes[0], comp)
    comp.scenes[0].flat_vector_scene["reviewStatus"] = "NEEDS_REVISION"
    comp.scenes[0].flat_vector_scene["approvedFingerprint"] = "different-meta"
    fp_after = scene_review_service.compute_scene_approval_fingerprint(comp.scenes[0], comp)
    assert fp_before == fp_after


def test_flat_vector_put_composition_invalidates_only_modified_scene_and_blocks_forged_approval(
    client: TestClient,
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    for sid in scene_ids:
        assert (
            client.patch(
                f"/api/v1/projects/{pid}/filmmaking/scenes/{sid}/review",
                json={"review_status": "APPROVED"},
            ).status_code
            == 200
        )

    ws = client.get(f"/api/v1/projects/{pid}/remotion")
    rec = ws.json()["composition_record"]
    comp = rec["composition"]

    # Mutate scene 1's flat_vector_scene (layout + transition + animation + asset ref + typography)
    comp["scenes"][0]["flat_vector_scene"]["layout"] = "SPLIT_COMPOSITION"
    comp["scenes"][0]["flat_vector_scene"]["transition"] = "HORIZONTAL_WIPE"
    comp["scenes"][0]["flat_vector_scene"]["typographyStyle"] = "PopAnimation"
    comp["scenes"][0]["flat_vector_scene"]["objects"][0]["movement"] = "ROTATE_SLOW"
    # Attempt to keep forged APPROVED in PUT payload
    comp["scenes"][0]["flat_vector_scene"]["reviewStatus"] = "APPROVED"

    saved = client.put(
        f"/api/v1/projects/{pid}/remotion",
        json={
            "production_mode": rec["production_mode"],
            "aspect_ratio": rec["aspect_ratio"],
            "fps": rec["fps"],
            "composition": comp,
        },
    )
    assert saved.status_code == 200, saved.text
    scenes_after = saved.json()["composition"]["scenes"]
    # Modified scene 1 is invalidated and fingerprint stripped
    assert scenes_after[0]["flat_vector_scene"]["reviewStatus"] == "PENDING"
    assert "approvedFingerprint" not in scenes_after[0]["flat_vector_scene"]
    # Unchanged scene 2 retains APPROVED + valid fingerprint
    assert scenes_after[1]["flat_vector_scene"]["reviewStatus"] == "APPROVED"
    assert scenes_after[1]["flat_vector_scene"].get("approvedFingerprint")


def test_lyrics_change_direct_api_and_put_composition_all_invalidate_approval(
    client: TestClient, temp_db_session
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)

    def _approve_all() -> None:
        for sid in scene_ids:
            r = client.patch(
                f"/api/v1/projects/{pid}/filmmaking/scenes/{sid}/review",
                json={"review_status": "APPROVED"},
            )
            assert r.status_code == 200, r.text

    # 1. Direct DB mutation of music_sync.lyrics_cues invalidates fingerprint gate
    _approve_all()
    session, _factory = temp_db_session
    rec_db = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec_db is not None
    mutated = dict(rec_db.composition_json)
    ms = dict(mutated["music_sync"])
    cues = [dict(c) for c in ms["lyrics_cues"]]
    cues[0]["text"] = "Lời bài hát bị chỉnh trực tiếp trong DB!"
    ms["lyrics_cues"] = cues
    mutated["music_sync"] = ms
    rec_db.composition_json = mutated
    session.commit()

    comp_after_direct = MotionCompositionPayload.model_validate(rec_db.composition_json)
    ok_direct, blocked_direct = scene_review_service.evaluate_scene_review_gate(comp_after_direct)
    assert ok_direct is False
    assert len(blocked_direct) == 2

    # 2. PUT /remotion changing music_sync.lyrics_cues invalidates approval to PENDING
    _approve_all()
    ws = client.get(f"/api/v1/projects/{pid}/remotion").json()["composition_record"]
    comp_put = ws["composition"]
    comp_put["music_sync"]["lyrics_cues"][0]["text"] = "Lời bài hát mới qua PUT composition"
    saved = client.put(
        f"/api/v1/projects/{pid}/remotion",
        json={
            "production_mode": ws["production_mode"],
            "aspect_ratio": ws["aspect_ratio"],
            "fps": ws["fps"],
            "composition": comp_put,
        },
    )
    assert saved.status_code == 200, saved.text
    for sc in saved.json()["composition"]["scenes"]:
        assert sc["flat_vector_scene"]["reviewStatus"] == "PENDING"
        assert "approvedFingerprint" not in sc["flat_vector_scene"]

    # 3. API mutation via Music Studio lyrics update + sync-to-remotion invalidates approval
    _approve_all()
    # Create/update SongProject lyrics and sync to Remotion
    song_resp = client.put(
        f"/api/v1/projects/{pid}/music-studio/lyrics",
        json={
            "title": "Bài hát test",
            "full_lyrics_text": "Dòng lời mới đồng bộ từ Music Studio API\nDòng điệp khúc mới bùng nổ",
        },
    )
    assert song_resp.status_code == 200, song_resp.text
    tl_resp = client.put(
        f"/api/v1/projects/{pid}/music-studio/timeline",
        json={
            "lyrics_timings": [
                {
                    "line_id": "api-1",
                    "section_label": "MỞ ĐẦU",
                    "text": "Dòng lời mới đồng bộ từ Music Studio API",
                    "start_sec": 0.0,
                    "end_sec": 4.0,
                }
            ]
        },
    )
    assert tl_resp.status_code == 200, tl_resp.text
    sync_resp = client.post(f"/api/v1/projects/{pid}/music-studio/sync-to-remotion")
    assert sync_resp.status_code == 200, sync_resp.text

    session.expire_all()
    rec_after_api = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec_after_api is not None
    comp_after_api = MotionCompositionPayload.model_validate(rec_after_api.composition_json)
    ok_api, blocked_api = scene_review_service.evaluate_scene_review_gate(comp_after_api)
    assert ok_api is False
    assert len(blocked_api) == 2
