from __future__ import annotations

import io
import math
import struct
import subprocess
import wave
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.storage import detect_ffmpeg
from app.providers.gemini_tts import GeminiTTSProvider
from app.providers.google_veo import GoogleVeoVideoProvider, KlingVideoProvider


def _make_wav_bytes(freq: float = 260.0, dur: float = 1.0) -> bytes:
    rate = 24000
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = bytearray()
        for i in range(int(rate * dur)):
            sample = int(6000 * math.sin(2.0 * math.pi * freq * i / rate))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _make_mp4_bytes(tmp_path: Path) -> bytes:
    ffmpeg_bin = str(detect_ffmpeg().get("ffmpeg_path") or "ffmpeg")
    out = tmp_path / "flow_clip.mp4"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f", "lavfi",
            "-i", "color=c=#55b8c8:s=640x360:r=24:d=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out.read_bytes()


def test_real_veo_kling_tts_providers_require_credentials() -> None:
    veo = GoogleVeoVideoProvider(api_key="")
    assert veo.is_configured() is False
    assert veo.test_connection().status == "PENDING_CREDENTIALS"

    tts = GeminiTTSProvider(api_key="")
    assert tts.is_configured() is False
    assert len(tts.list_voices()) >= 4

    kling = KlingVideoProvider()
    assert kling.capability_spec().supports_camera_control is False


def test_m6_video_takes_and_google_flow_handoff_import(
    client: TestClient,
    tmp_path: Path,
) -> None:
    # Create project + 2 manual scenes
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Dự án M6 Video Takes", "aspect_ratio": "16:9", "target_duration_sec": 60},
    ).json()
    pid = proj["id"]
    sb = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Cảnh mở đầu M6", "duration_sec": 4, "video_prompt": "Slow dolly shot of dark lab"},
    ).json()
    scene_id = sb["scenes"][0]["id"]

    # 1. Workspace returns capability matrix + preflight
    ws = client.get(f"/api/v1/projects/{pid}/video-takes")
    assert ws.status_code == 200
    ws_data = ws.json()
    assert len(ws_data["capabilities"]) == 3
    assert ws_data["capabilities"][0]["supports_camera_control"] is False

    # Paid Video API is OFF by default (Google Flow Subscription is default strategy!)
    blocked_default = client.post(
        f"/api/v1/projects/{pid}/video-takes/generate",
        json={"scene_id": scene_id, "prompt": "Slow dolly shot", "confirm_cost": True},
    )
    assert blocked_default.status_code == 400

    # User explicitly opts in to enable paid Video API in Settings
    cur_settings = client.get("/api/v1/settings").json()["settings"]
    cur_settings["enable_paid_video_api"] = True
    assert client.patch("/api/v1/settings", json=cur_settings).status_code == 200

    # 2. Cost confirmation is mandatory
    unconfirmed = client.post(
        f"/api/v1/projects/{pid}/video-takes/generate",
        json={"scene_id": scene_id, "prompt": "Slow dolly shot", "confirm_cost": False},
    )
    assert unconfirmed.status_code == 400

    # 3. Unsupported duration rejected based on capability spec
    bad_dur = client.post(
        f"/api/v1/projects/{pid}/video-takes/generate",
        json={"scene_id": scene_id, "prompt": "Slow dolly shot", "duration_seconds": 9, "confirm_cost": True},
    )
    assert bad_dur.status_code == 400

    # 4. Generate 2 real MP4 takes via mock Veo provider
    gen = client.post(
        f"/api/v1/projects/{pid}/video-takes/generate",
        json={
            "scene_id": scene_id,
            "prompt": "Slow dolly shot of dark lab",
            "aspect_ratio": "16:9",
            "duration_seconds": 6,
            "resolution": "720p",
            "num_takes": 2,
            "confirm_cost": True,
        },
    )
    assert gen.status_code == 201
    takes = gen.json()
    assert len(takes) == 2
    assert takes[0]["provider_task_id"] == "operations/mock-veo-task-123"
    assert takes[0]["width"] == 640 and takes[0]["height"] == 360

    # 5. Export Google Flow Manual Handoff ZIP bundle
    export = client.post(f"/api/v1/projects/{pid}/scenes/{scene_id}/flow-handoff/export")
    assert export.status_code == 200
    exp_data = export.json()
    zip_resp = client.get(exp_data["download_url"])
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content), "r") as zf:
        names = zf.namelist()
        assert "handoff_manifest.json" in names
        assert "scene_brief.md" in names

    # 6. Import clip downloaded from Google Flow onto same scene
    mp4_bytes = _make_mp4_bytes(tmp_path)
    imp = client.post(
        f"/api/v1/projects/{pid}/scenes/{scene_id}/flow-handoff/import",
        data={"notes": "Imported from Google Flow", "source_model": "flow-veo"},
        files={"file": ("flow_clip.mp4", mp4_bytes, "video/mp4")},
    )
    assert imp.status_code == 201
    flow_take = imp.json()
    assert flow_take["provider"] == "google_flow_handoff"
    assert flow_take["scene_id"] == scene_id

    # 7. Select Flow take as final take for scene
    sel = client.patch(
        f"/api/v1/projects/{pid}/video-takes/{flow_take['id']}",
        json={"status": "SELECTED", "is_favorite": True},
    )
    assert sel.status_code == 200
    assert sel.json()["status"] == "SELECTED"
    assert sel.json()["is_favorite"] is True


def test_m7_tts_music_subtitles_and_real_ffmpeg_render(
    client: TestClient,
    tmp_path: Path,
) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Dự án M7 Render Hoàn Chỉnh", "aspect_ratio": "16:9", "target_duration_sec": 60},
    ).json()
    pid = proj["id"]

    sb = client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Cảnh 1 Mở đầu", "duration_sec": 2, "narration_text": "Xin chào đây là cảnh mở đầu kiểm thử."},
    ).json()
    scene_1_id = sb["scenes"][0]["id"]
    client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Cảnh 2 Kết thúc", "duration_sec": 2, "narration_text": "Và đây là cảnh kết thúc của bản dựng."},
    )

    # Import real clip for Scene 1 so render mixes video clip + placeholder/image scene
    imp = client.post(
        f"/api/v1/projects/{pid}/scenes/{scene_1_id}/flow-handoff/import",
        files={"file": ("scene1.mp4", _make_mp4_bytes(tmp_path), "video/mp4")},
    ).json()
    client.patch(f"/api/v1/projects/{pid}/video-takes/{imp['id']}", json={"status": "SELECTED"})

    # 1. Generate real WAV TTS track
    tts = client.post(
        f"/api/v1/projects/{pid}/audio/tts",
        json={
            "title": "Giọng đọc chính",
            "text": "Xin chào, đây là kiểm thử giọng đọc tiếng Việt.",
            "voice_id": "Kore",
            "confirm_cost": True,
        },
    )
    assert tts.status_code == 201
    assert tts.json()["duration_ms"] >= 1000

    # 2. Upload royalty-free background music WAV
    music = client.post(
        f"/api/v1/projects/{pid}/audio/upload",
        data={"track_type": "MUSIC", "title": "Nhạc nền kiểm thử", "volume_db": "-14", "rights_note": "Tự tạo kiểm thử"},
        files={"file": ("bgm.wav", _make_wav_bytes(220.0, 2.0), "audio/wav")},
    )
    assert music.status_code == 201

    # 3. Auto-generate SRT subtitles from scenes
    subs = client.post(
        f"/api/v1/projects/{pid}/subtitles",
        json={"language": "vi", "format": "SRT", "auto_generate_from_scenes": True, "burn_in": False},
    )
    assert subs.status_code == 200
    assert "00:00:00,000 --> 00:00:02,000" in subs.json()["content_text"]

    # 4. Estimate render & verify honest upscale warning (source 640x360 -> target 1280x720)
    est = client.get(f"/api/v1/projects/{pid}/render/estimate?preset=16:9_720P").json()
    assert est["will_upscale"] is True
    assert est["voice_tracks_count"] == 1
    assert est["music_tracks_count"] == 1
    assert est["has_subtitles"] is True

    # 5. Execute REAL FFmpeg render -> MP4 with video + mixed voice/music + soft subtitle stream
    rendered = client.post(
        f"/api/v1/projects/{pid}/render",
        json={
            "title": "Bản xuất M7 HD 720p",
            "preset": "16:9_720P",
            "burn_subtitles": False,
            "audio_ducking": True,
            "transition_type": "FADE",
        },
    )
    assert rendered.status_code == 201
    out = rendered.json()
    assert out["status"] == "SUCCEEDED"
    assert out["target_width"] == 1280
    assert out["target_height"] == 720
    assert out["upscaled"] is True
    assert out["has_audio"] is True
    assert out["size_bytes"] > 1000
    assert out["duration_ms"] >= 3000

    # Verify Video Library lists the rendered MP4 and serves it cleanly
    lib = client.get("/api/v1/renders").json()
    assert any(r["id"] == out["id"] for r in lib)
    mp4_stream = client.get(out["video_url"])
    assert mp4_stream.status_code == 200


def test_m8_ai_film_studio_and_continuity_checker(client: TestClient) -> None:
    created = client.post(
        "/api/v1/films",
        json={
            "title": "Quỹ Đạo Neon: Tập Kiểm Thử",
            "genre": "SCI_FI",
            "aspect_ratio": "16:9",
            "target_duration_sec": 120,
            "logline": "Tín hiệu lạ từ Kepler-186f.",
        },
    )
    assert created.status_code == 201
    film = created.json()
    pid = film["project_id"]

    # Generate Story Bible + Characters + Locations + Screenplay scenes
    gen = client.post(
        f"/api/v1/films/{pid}/generate-screenplay",
        json={"target_scenes": 2, "director_prompt": "Tông phim cyberpunk tối giản"},
    )
    assert gen.status_code == 200
    film_data = gen.json()
    assert len(film_data["characters"]) == 2
    assert len(film_data["locations"]) == 1
    assert len(film_data["scenes"]) == 2

    # Run continuity checker -> detects missing reference images for characters & location
    checked = client.post(f"/api/v1/films/{pid}/continuity-check")
    assert checked.status_code == 200
    issues = checked.json()["continuity_issues"]
    assert len(issues) >= 2
    first_issue_id = issues[0]["id"]

    # Mark first continuity issue resolved
    res = client.patch(f"/api/v1/films/{pid}/continuity/{first_issue_id}?resolved=true")
    assert res.status_code == 200
    assert any(i["id"] == first_issue_id and i["resolved"] is True for i in res.json()["continuity_issues"])

    # Approve Story Bible
    appr = client.post(f"/api/v1/films/{pid}/approve-story")
    assert appr.status_code == 200
    assert appr.json()["story_bible"]["approval_status"] == "APPROVED"


def test_m9_backup_verify_restore_cleanup_and_diagnostics(client: TestClient) -> None:
    # 1. Create initial project
    p1 = client.post("/api/v1/projects", json={"title": "Dự án Trước Sao Lưu M9"}).json()
    p1_id = p1["id"]

    # 2. Create backup & verify SHA-256 integrity
    bk = client.post("/api/v1/system/backups")
    assert bk.status_code == 201
    bk_name = bk.json()["filename"]
    assert bk.json()["manifest_summary"]["has_database"] is True

    ver = client.post(f"/api/v1/system/backups/{bk_name}/verify")
    assert ver.status_code == 200
    assert ver.json()["ok"] is True
    assert ver.json()["checked_files"] >= 1

    # 3. Create a second project AFTER backup
    p2 = client.post("/api/v1/projects", json={"title": "Dự án Sau Sao Lưu (Sẽ bị hoàn tác)"}).json()
    p2_id = p2["id"]
    assert len(client.get("/api/v1/projects").json()) == 2

    # 4. Restore requires explicit confirmation
    denied = client.post("/api/v1/system/backups/restore", json={"filename": bk_name, "confirm_restore": False})
    assert denied.status_code == 400

    # 5. Restore backup -> DB reverts cleanly to pre-backup state (p1 present, p2 gone)
    restored = client.post("/api/v1/system/backups/restore", json={"filename": bk_name, "confirm_restore": True})
    assert restored.status_code == 200
    assert restored.json()["ok"] is True

    projects_after = client.get("/api/v1/projects").json()
    ids_after = [p["id"] for p in projects_after]
    assert p1_id in ids_after
    assert p2_id not in ids_after

    # 6. Temp cleanup & Diagnostics (zero secret leaks)
    clean = client.post("/api/v1/system/cleanup-temp")
    assert clean.status_code == 200

    diag = client.get("/api/v1/system/diagnostics")
    assert diag.status_code == 200
    d = diag.json()
    assert d["database_status"]["ok"] is True
    assert "AIza" not in str(d)
