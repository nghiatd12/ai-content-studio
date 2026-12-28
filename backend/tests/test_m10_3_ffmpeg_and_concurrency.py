from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import storage
from app.models import MotionComposition, Project, RenderOutput
from app.schemas.remotion import MotionCompositionPayload
from app.services import caption_engine_service, flat_vector_mv_service


def _make_fake_bin(path: Path, exit_code: int = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"@echo off\nexit /b {exit_code}\n", encoding="utf-8")
    return path


def _create_flat_vector_project(client: TestClient) -> tuple[str, list[str]]:
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "M10.3 FFmpeg & Concurrency Test",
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
                    "duration_sec": 3.0,
                    "color_key": "NAVY",
                    "layout": "HORIZONTAL_JOURNEY",
                    "typography_style": "WordReveal",
                    "transition": "SHAPE_CIRCLE_EXPAND",
                    "highlight_words": ["chuyến tàu"],
                },
                {
                    "section_type": "CHORUS",
                    "label": "ĐIỆP KHÚC",
                    "lines": ["Hành trình sáng tạo xuyên qua thành phố tương lai!"],
                    "duration_sec": 3.0,
                    "color_key": "ROYAL_BLUE",
                    "layout": "CHORUS_HIGHLIGHT",
                    "typography_style": "WordByWordHighlight",
                    "transition": "TYPOGRAPHY_ZOOM",
                    "highlight_words": ["tương lai"],
                },
            ],
        },
    )
    assert gen.status_code == 201, gen.text
    return pid, [s["scene_id"] for s in gen.json()["composition"]["scenes"]]


def _approve_all(client: TestClient, pid: str, scene_ids: list[str]) -> None:
    for sid in scene_ids:
        r = client.patch(
            f"/api/v1/projects/{pid}/filmmaking/scenes/{sid}/review",
            json={"review_status": "APPROVED"},
        )
        assert r.status_code == 200, r.text


# ==================== Cases 1-4: Unified FFmpeg PATH Discovery ====================


def test_case1_and_case4_explicit_ffmpeg_path_with_windows_spaces(
    tmp_path: Path, monkeypatch
) -> None:
    spaced_dir = tmp_path / "My Media Tools With Spaces" / "ffmpeg bin"
    fake_ffmpeg = _make_fake_bin(spaced_dir / "ffmpeg.cmd", exit_code=0)
    fake_ffprobe = _make_fake_bin(spaced_dir / "ffprobe.cmd", exit_code=0)

    monkeypatch.setenv("FFMPEG_PATH", f'"{fake_ffmpeg}"')
    monkeypatch.setenv("FFPROBE_PATH", f'"{fake_ffprobe}"')
    monkeypatch.setattr(storage, "_is_runnable_executable", lambda p: p.is_file())

    info = storage.detect_ffmpeg()
    assert info["available"] is True
    assert info["source"] == "FFMPEG_PATH"
    assert info["ffmpeg_path"] == str(fake_ffmpeg.resolve())
    assert info["ffprobe_path"] == str(fake_ffprobe.resolve())

    env, _ = storage.build_ffmpeg_subprocess_env({"PATH": "C:\\Windows\\System32"})
    assert env["FFMPEG_PATH"] == str(fake_ffmpeg.resolve())
    assert env["FFPROBE_PATH"] == str(fake_ffprobe.resolve())
    assert env["PATH"].split(os.pathsep)[0] == str(spaced_dir.resolve())


def test_case2_ffmpeg_discovery_via_path(tmp_path: Path, monkeypatch) -> None:
    path_dir = tmp_path / "path_bin"
    fake_ffmpeg = _make_fake_bin(path_dir / "ffmpeg.exe", exit_code=0)
    fake_ffprobe = _make_fake_bin(path_dir / "ffprobe.exe", exit_code=0)

    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFPROBE_PATH", raising=False)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: str(fake_ffmpeg) if name == "ffmpeg" else (str(fake_ffprobe) if name == "ffprobe" else None),
    )
    monkeypatch.setattr(storage, "_is_runnable_executable", lambda p: p.is_file())

    info = storage.detect_ffmpeg()
    assert info["available"] is True
    assert info["source"] == "PATH"
    assert info["ffmpeg_path"] == str(fake_ffmpeg.resolve())
    assert info["ffprobe_path"] == str(fake_ffprobe.resolve())


def test_case3_missing_or_unrunnable_ffmpeg_fails_cleanly(tmp_path: Path, monkeypatch) -> None:
    # 3a. Configured FFMPEG_PATH does not exist
    monkeypatch.setenv("FFMPEG_PATH", str(tmp_path / "nonexistent" / "ffmpeg.exe"))
    info_missing = storage.detect_ffmpeg()
    assert info_missing["available"] is False
    assert info_missing["source"] == "FFMPEG_PATH_INVALID"
    with pytest.raises(RuntimeError, match="FFMPEG_PATH"):
        storage.build_ffmpeg_subprocess_env()

    # 3b. Configured FFMPEG_PATH exists as file but is NOT runnable
    broken_bin = _make_fake_bin(tmp_path / "broken" / "ffmpeg.exe", exit_code=1)
    monkeypatch.setenv("FFMPEG_PATH", str(broken_bin))
    monkeypatch.setattr(storage, "_is_runnable_executable", lambda p: False)
    info_broken = storage.detect_ffmpeg()
    assert info_broken["available"] is False
    with pytest.raises(RuntimeError):
        storage.build_ffmpeg_subprocess_env()

    # 3c. No FFMPEG_PATH, not in PATH, no local fallback
    monkeypatch.delenv("FFMPEG_PATH", raising=False)
    monkeypatch.delenv("FFPROBE_PATH", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    info_none = storage.detect_ffmpeg()
    assert info_none["available"] is False
    with pytest.raises(RuntimeError, match="Không tìm thấy FFmpeg"):
        storage.build_ffmpeg_subprocess_env()


# ==================== Cases 5-6: Concurrency Resolution ====================


def test_case5_and_case6_concurrency_defaults_to_1_and_handles_invalid_safely(monkeypatch) -> None:
    monkeypatch.delenv("REMOTION_CONCURRENCY", raising=False)
    assert flat_vector_mv_service.resolve_flat_vector_concurrency() == 1

    # Invalid / malicious / oversized / unverified >1 values all clamp/fallback safely to 1
    for bad_val in ("", "abc", "0", "-5", "2", "8", "999", None):
        if bad_val is None:
            monkeypatch.delenv("REMOTION_CONCURRENCY", raising=False)
        else:
            monkeypatch.setenv("REMOTION_CONCURRENCY", bad_val)
        assert flat_vector_mv_service.resolve_flat_vector_concurrency() == 1

    assert flat_vector_mv_service.resolve_flat_vector_concurrency("not-a-number") == 1
    assert flat_vector_mv_service.resolve_flat_vector_concurrency(-10) == 1
    assert flat_vector_mv_service.resolve_flat_vector_concurrency(4) == 1


# ==================== Cases 7-10: Single-Flight Lock, Sequential Dual-Aspect & Cleanup ====================


def test_case7_prevents_two_heavy_renders_running_concurrently(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all(client, pid, scene_ids)
    session, _factory = temp_db_session
    proj = session.query(Project).filter(Project.id == pid).first()
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert proj is not None and rec is not None
    comp = MotionCompositionPayload.model_validate(rec.composition_json)

    # Simulate an active heavy render holding the lock
    acquired = flat_vector_mv_service._HEAVY_RENDER_LOCK.acquire(blocking=False)
    assert acquired is True
    try:
        with pytest.raises(RuntimeError, match="tiến trình render nặng khác"):
            flat_vector_mv_service._render_single_flat_vector_variant(
                session,
                proj,
                comp,
                aspect_ratio="16:9",
                title="Overlapping Render",
                preset_key="FV_MV_16x9_1080P_30FPS",
            )
    finally:
        flat_vector_mv_service._HEAVY_RENDER_LOCK.release()


def test_case8_horizontal_and_vertical_execute_strictly_sequentially(
    client: TestClient, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all(client, pid, scene_ids)

    events: list[str] = []
    active_count = 0
    max_active = 0

    def _fake_variant(db, project, comp, aspect_ratio, title, preset_key, concurrency=None):
        nonlocal active_count, max_active
        active_count += 1
        max_active = max(max_active, active_count)
        events.append(f"start:{aspect_ratio}")
        # Verify default concurrency is None (resolved to 1 inside real function)
        assert concurrency is None
        events.append(f"end:{aspect_ratio}")
        active_count -= 1
        return (
            {"id": f"r-{aspect_ratio}", "status": "SUCCEEDED", "size_bytes": 12345, "local_file_path": "fake.mp4"},
            Path("fake.mp4"),
            None,
        )

    monkeypatch.setattr(flat_vector_mv_service, "_render_single_flat_vector_variant", _fake_variant)
    monkeypatch.setattr(caption_engine_service, "run_render_qa_checks", lambda *a, **kw: None)

    res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    assert res.status_code == 201, res.text
    assert max_active == 1
    assert events == ["start:16:9", "end:16:9", "start:9:16", "end:9:16"]


def test_case9_and_case10_failed_render_cleans_temp_releases_lock_and_preserves_existing_files(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    _approve_all(client, pid, scene_ids)

    # Plant an existing user output file in project renders/ that must NOT be deleted on failure
    render_dir = storage.ensure_project_storage(pid) / "renders"
    existing_user_file = render_dir / "existing_user_master.mp4"
    existing_user_file.write_bytes(b"EXISTING_USER_MP4_DATA")

    captured_envs: list[dict[str, str]] = []
    real_subprocess_run = subprocess.run

    def _failing_subprocess(cmd, *args, **kwargs):
        if isinstance(cmd, list) and "--output" in cmd:
            captured_envs.append(dict(kwargs.get("env") or {}))
            # Simulate partial output file written before crash
            out_idx = cmd.index("--output") + 1
            Path(cmd[out_idx]).write_bytes(b"PARTIAL_CORRUPT")
            return subprocess.CompletedProcess(cmd, returncode=1, stdout="", stderr="Simulated render failure")
        return real_subprocess_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", _failing_subprocess)

    res = client.post(
        f"/api/v1/projects/{pid}/flat-vector/render-dual-aspect",
        json={"fps": 30, "render_horizontal_16_9": True, "render_vertical_9_16": True},
    )
    # 16:9 failed -> 9:16 must NOT start (only 1 subprocess call!)
    assert res.status_code == 503, res.text
    assert len(captured_envs) == 1
    assert captured_envs[0]["REMOTION_CONCURRENCY"] == "1"

    # Lock MUST be released after failure
    reacquired = flat_vector_mv_service._HEAVY_RENDER_LOCK.acquire(blocking=False)
    assert reacquired is True
    flat_vector_mv_service._HEAVY_RENDER_LOCK.release()

    # Temp dirs and partial output MUST be cleaned up, while existing user file MUST remain intact
    assert existing_user_file.exists()
    assert existing_user_file.read_bytes() == b"EXISTING_USER_MP4_DATA"
    leftover_tmps = list(render_dir.glob("_fv_tmp_*"))
    leftover_partials = list(render_dir.glob("flat_vector_mv_*.mp4"))
    assert leftover_tmps == []
    assert leftover_partials == []


# ==================== Case 12: Integration /filmmaking/dual-render with FLAT_VECTOR_MUSIC_VIDEO ====================


def test_case12_filmmaking_dual_render_enforces_flat_vector_gate(
    client: TestClient, temp_db_session, monkeypatch
) -> None:
    pid, scene_ids = _create_flat_vector_project(client)
    called: list[str] = []

    def _spy_render(*args, **kwargs):
        called.append(kwargs["caption_variant"])
        raise RuntimeError("REACHED_DUAL_RENDERER")

    monkeypatch.setattr(caption_engine_service, "_run_single_remotion_variant", _spy_render)

    # 1. PENDING scenes blocked on /filmmaking/dual-render
    res_pending = client.post(
        f"/api/v1/projects/{pid}/filmmaking/dual-render",
        json={
            "preset_key": "YOUTUBE_1080P",
            "fps": 30,
            "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
            "render_clean_master": True,
            "render_captioned_final": False,
        },
    )
    assert res_pending.status_code == 400, res_pending.text
    assert called == []
    session, _factory = temp_db_session
    assert session.query(RenderOutput).filter(RenderOutput.project_id == pid).all() == []

    # 2. Approve all scenes, then mutate lyrics_cues -> stale fingerprint blocked
    _approve_all(client, pid, scene_ids)
    rec = session.query(MotionComposition).filter(MotionComposition.project_id == pid).first()
    assert rec is not None
    comp = dict(rec.composition_json)
    ms = dict(comp["music_sync"])
    cues = [dict(c) for c in ms["lyrics_cues"]]
    cues[0]["text"] = "Stale lyrics after approval!"
    ms["lyrics_cues"] = cues
    comp["music_sync"] = ms
    rec.composition_json = comp
    session.commit()

    res_stale = client.post(
        f"/api/v1/projects/{pid}/filmmaking/dual-render",
        json={
            "preset_key": "YOUTUBE_1080P",
            "fps": 30,
            "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
            "render_clean_master": True,
            "render_captioned_final": False,
        },
    )
    assert res_stale.status_code == 400, res_stale.text
    assert called == []
    assert session.query(RenderOutput).filter(RenderOutput.project_id == pid).all() == []

    # 3. Re-approve all scenes -> valid fingerprint -> allowed to proceed to renderer
    _approve_all(client, pid, scene_ids)
    res_ok = client.post(
        f"/api/v1/projects/{pid}/filmmaking/dual-render",
        json={
            "preset_key": "YOUTUBE_1080P",
            "fps": 30,
            "production_mode": "FLAT_VECTOR_MUSIC_VIDEO",
            "render_clean_master": True,
            "render_captioned_final": False,
        },
    )
    assert res_ok.status_code == 503, res_ok.text
    assert "REACHED_DUAL_RENDERER" in res_ok.json()["detail"]
    assert called == ["CLEAN_MASTER"]
