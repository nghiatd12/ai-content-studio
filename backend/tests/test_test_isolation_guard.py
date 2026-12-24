"""The test session must never point at the real local database or storage."""
from __future__ import annotations

import os
from pathlib import Path

import conftest
from app.core.config import get_settings
from app.db.session import engine

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_engine_and_storage_are_outside_real_data() -> None:
    db_path = Path(engine.url.database or "")
    assert not conftest._is_protected(db_path)
    assert not db_path.resolve().is_relative_to((REPO_ROOT / "data").resolve())
    assert not conftest._is_protected(get_settings().resolved_storage_root)


def test_guard_flags_real_paths_on_windows_and_posix_forms() -> None:
    assert conftest._is_protected(REPO_ROOT / "data" / "ai_content_studio.db")
    assert conftest._is_protected(REPO_ROOT / "backend" / ".." / "data" / "ai_content_studio.db")
    assert conftest._is_protected(Path((REPO_ROOT / "storage" / "projects").as_posix()))
    assert not conftest._is_protected(REPO_ROOT / "data2" / "x.db")


def test_api_keys_blanked_for_offline_tests() -> None:
    if os.environ.get("RUN_LIVE_GEMINI_SMOKE") == "1":
        return
    assert os.environ.get("GEMINI_API_KEY") == ""
    assert get_settings().get_env_secret("GEMINI_API_KEY") is None
