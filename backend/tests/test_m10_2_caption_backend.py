from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.models.filmmaking import CaptionTrack


def _create_project(client: TestClient) -> str:
    response = client.post(
        "/api/v1/projects",
        json={
            "title": "Caption Backend Test",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "audio_mode": "NARRATION",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _build_track(client: TestClient, project_id: str) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/captions/build",
        json={
            "transcript_text": "Đêm khuya, tiếng gõ vang lên.",
            "total_duration_sec": 4,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize(
    "word,duration",
    [
        ({"word": "đêm", "start_sec": 1, "end_sec": 1}, 4),
        ({"word": "đêm", "start_sec": 2, "end_sec": 1}, 4),
        ({"word": "đêm", "start_sec": 0, "end_sec": 1.1}, 1),
        ({"word": "   ", "start_sec": 0, "end_sec": 0.5}, 4),
    ],
)
def test_caption_build_rejects_empty_or_invalid_word_timing(
    client: TestClient, word: dict, duration: float
) -> None:
    project_id = _create_project(client)
    response = client.post(
        f"/api/v1/projects/{project_id}/captions/build",
        json={
            "total_duration_sec": duration,
            "explicit_words": [word],
        },
    )
    assert response.status_code in (400, 422), response.text


def test_caption_update_persists_custom_groups_and_style_and_invalidates_approval(
    client: TestClient,
) -> None:
    project_id = _create_project(client)
    built = _build_track(client, project_id)
    approved = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"approve_proofread": True},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["proofread_status"] == "APPROVED"

    updated = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={
            "groups": [
                {
                    "group_index": 1,
                    "start_sec": 0.25,
                    "end_sec": 1.5,
                    "text": "Đêm khuya,",
                    "words": [
                        {"word": "Đêm", "start_sec": 0.25, "end_sec": 0.8},
                        {"word": "khuya,", "start_sec": 0.8, "end_sec": 1.5},
                    ],
                    "line_break_after": [],
                },
                {
                    "group_index": 2,
                    "start_sec": 1.6,
                    "end_sec": 3.5,
                    "text": "tiếng gõ vang lên.",
                    "words": [
                        {"word": "tiếng", "start_sec": 1.6, "end_sec": 2.0},
                        {"word": "gõ", "start_sec": 2.0, "end_sec": 2.4},
                        {"word": "vang", "start_sec": 2.4, "end_sec": 2.9},
                        {"word": "lên.", "start_sec": 2.9, "end_sec": 3.5},
                    ],
                    "line_break_after": [1],
                },
            ],
            "style": {
                "position": "LOWER_THIRD",
                "font_family": "BE_VIETNAM_PRO",
                "font_size": 56,
                "max_chars_per_line": 24,
                "max_lines": 2,
                "entry_effect": "FADE",
            },
        },
    )

    assert updated.status_code == 200, updated.text
    payload = updated.json()
    assert payload["groups"][1]["line_break_after"] == [1]
    assert payload["style"]["position"] == "LOWER_THIRD"
    assert payload["style"]["font_size"] == 56
    assert payload["proofread_status"] == "DRAFT"
    assert payload["transcript_approved"] is False
    assert payload["groups"][0]["text"] == "Đêm khuya,"
    assert payload["word_count"] == 6
    assert built["proofread_status"] == "DRAFT"

    reloaded = client.get(f"/api/v1/projects/{project_id}/captions")
    assert reloaded.status_code == 200
    assert reloaded.json()["groups"] == payload["groups"]
    assert reloaded.json()["style"] == payload["style"]


def test_caption_timing_provenance_change_invalidates_proofread_approval(client: TestClient) -> None:
    project_id = _create_project(client)
    _build_track(client, project_id)
    approved = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"approve_proofread": True},
    )
    assert approved.status_code == 200, approved.text

    updated = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"timing_source": "USER_EDITED"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["proofread_status"] == "DRAFT"
    assert updated.json()["transcript_approved"] is False


def test_caption_group_requires_explicit_break_markers_not_newlines_in_text(client: TestClient) -> None:
    project_id = _create_project(client)
    built = _build_track(client, project_id)
    groups = built["groups"]
    groups[0]["text"] = groups[0]["text"] + "\n"
    response = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"groups": groups},
    )
    assert response.status_code == 422, response.text


def test_caption_update_rejects_line_breaks_exceeding_max_lines(client: TestClient) -> None:
    project_id = _create_project(client)
    _build_track(client, project_id)
    response = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={
            "groups": [
                {
                    "group_index": 1,
                    "start_sec": 0.25,
                    "end_sec": 2.4,
                    "text": "Đêm khuya, tiếng gõ vang lên.",
                    "words": [
                        {"word": "Đêm", "start_sec": 0.25, "end_sec": 0.6},
                        {"word": "khuya,", "start_sec": 0.6, "end_sec": 0.9},
                        {"word": "tiếng", "start_sec": 0.9, "end_sec": 1.3},
                        {"word": "gõ", "start_sec": 1.3, "end_sec": 1.6},
                        {"word": "vang", "start_sec": 1.6, "end_sec": 2.0},
                        {"word": "lên.", "start_sec": 2.0, "end_sec": 2.4},
                    ],
                    "line_break_after": [1, 3],
                }
            ],
            "style": {"max_lines": 2},
        },
    )
    assert response.status_code in (400, 422), response.text


def test_caption_update_rejects_overlapping_groups(client: TestClient) -> None:
    project_id = _create_project(client)
    _build_track(client, project_id)
    response = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={
            "groups": [
                {
                    "group_index": 1,
                    "start_sec": 0.2,
                    "end_sec": 2.0,
                    "text": "Đêm khuya, tiếng",
                    "words": [
                        {"word": "Đêm", "start_sec": 0.2, "end_sec": 0.8},
                        {"word": "khuya,", "start_sec": 0.8, "end_sec": 1.2},
                        {"word": "tiếng", "start_sec": 1.2, "end_sec": 1.8},
                    ],
                },
                {
                    "group_index": 2,
                    "start_sec": 1.5,
                    "end_sec": 3.0,
                    "text": "gõ vang lên.",
                    "words": [
                        {"word": "gõ", "start_sec": 1.8, "end_sec": 2.2},
                        {"word": "vang", "start_sec": 2.2, "end_sec": 2.6},
                        {"word": "lên.", "start_sec": 2.6, "end_sec": 3.0},
                    ],
                },
            ]
        },
    )
    assert response.status_code in (400, 422), response.text


def test_legacy_caption_word_array_remains_readable_and_upgrades_on_edit(
    client: TestClient, temp_db_session
) -> None:
    project_id = _create_project(client)
    _build_track(client, project_id)
    session, factory = temp_db_session
    track = session.query(CaptionTrack).filter(CaptionTrack.project_id == project_id).first()
    assert track is not None
    track.words_json = [{"word": "Ừ", "start_sec": 0.0, "end_sec": 0.1, "highlight": False}]
    track.original_transcript = "Ừ"
    session.commit()

    read_response = client.get(f"/api/v1/projects/{project_id}/captions")
    assert read_response.status_code == 200, read_response.text
    assert read_response.json()["words"][0]["word"] == "Ừ"

    update_response = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"style": {"position": "TOP"}},
    )
    assert update_response.status_code == 200, update_response.text
    session.expire_all()
    upgraded = session.query(CaptionTrack).filter(CaptionTrack.project_id == project_id).first()
    assert isinstance(upgraded.words_json, dict)
    assert upgraded.words_json["version"] == 2
    assert update_response.json()["style"]["position"] == "TOP"


def test_caption_update_rejects_layout_limits_outside_allowed_range(client: TestClient) -> None:
    project_id = _create_project(client)
    _build_track(client, project_id)
    response = client.put(
        f"/api/v1/projects/{project_id}/captions",
        json={"style": {"position": "OFFSCREEN", "font_size": 400}},
    )
    assert response.status_code == 422, response.text
