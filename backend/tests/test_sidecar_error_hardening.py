"""TTS sidecar / FFmpeg failures must not leak stderr, tracebacks, paths or secrets over HTTP."""
from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException

import app.providers.local_vietnamese_tts as tts
import app.services.voice_studio_service as voice

FAKE_SECRET = "AIza" + "X" * 35
LEAKY_STDERR = (
    "Traceback (most recent call last):\n"
    '  File "C:\\Users\\User\\secret_dir\\korvatts\\model.py", line 42, in load\n'
    f"    api_key={FAKE_SECRET}\n"
    "RuntimeError: boom at /home/user/.cache/zerotts/model.onnx\n"
)
LEAK_MARKERS = ["Traceback", "C:\\Users", "/home/user", "secret_dir", FAKE_SECRET, "RuntimeError", "model.py"]


def _assert_no_leak(text: str) -> None:
    for marker in LEAK_MARKERS:
        assert marker not in text, f"leaked {marker!r} in {text!r}"


class _FakePopen:
    def __init__(self, stdout: str, stderr: str, returncode: int) -> None:
        self._out, self._err, self.returncode = stdout, stderr, returncode

    def communicate(self, timeout: int | None = None) -> tuple[str, str]:
        return self._out, self._err

    def terminate(self) -> None: ...
    def wait(self, timeout: int | None = None) -> int:
        return self.returncode

    def kill(self) -> None: ...


def _synthesize(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, stdout: str, stderr: str, rc: int) -> HTTPException:
    monkeypatch.setattr(tts.subprocess, "Popen", lambda *a, **k: _FakePopen(stdout, stderr, rc))
    mgr = tts.LocalTTSSidecarManager()
    with pytest.raises(HTTPException) as err:
        mgr.synthesize_to_wav(provider="korvatts", text="xin chào", out_wav_path=tmp_path / "o.wav", voice="bao_kim")
    return err.value


def _emit(payload: dict[str, Any]) -> str:
    return "TTS_SIDECAR_JSON:" + json.dumps(payload) + "\n"


def test_sidecar_crash_without_json_returns_generic_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING, logger="ai_content_studio.providers.local_tts")
    exc = _synthesize(monkeypatch, tmp_path, stdout="", stderr=LEAKY_STDERR, rc=1)
    assert exc.status_code == 500
    _assert_no_leak(str(exc.detail))
    assert "mã tham chiếu" in str(exc.detail)
    # Details are kept for operators in the backend log, with the secret redacted.
    logged = caplog.text
    assert "RuntimeError" in logged
    assert FAKE_SECRET not in logged


def test_sidecar_error_field_with_exception_text_is_not_forwarded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    stdout = _emit({"ok": False, "error": LEAKY_STDERR, "provider": "korvatts"})
    exc = _synthesize(monkeypatch, tmp_path, stdout=stdout, stderr=LEAKY_STDERR, rc=1)
    assert exc.status_code == 500
    _assert_no_leak(str(exc.detail))


def test_sidecar_malformed_json_is_handled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exc = _synthesize(monkeypatch, tmp_path, stdout="TTS_SIDECAR_JSON:{not json\n", stderr=LEAKY_STDERR, rc=0)
    assert exc.status_code == 500
    _assert_no_leak(str(exc.detail))


def test_insufficient_ram_maps_to_fixed_507(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    stdout = _emit({"ok": False, "error_code": "INSUFFICIENT_RAM", "error": "C:\\Users\\User\\x " + FAKE_SECRET})
    exc = _synthesize(monkeypatch, tmp_path, stdout=stdout, stderr="", rc=3)
    assert exc.status_code == 507
    _assert_no_leak(str(exc.detail))
    assert "RAM" in str(exc.detail)


def test_unknown_error_code_is_not_echoed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    stdout = _emit({"ok": False, "error_code": "C:\\Users\\User\\evil", "error": "x"})
    exc = _synthesize(monkeypatch, tmp_path, stdout=stdout, stderr="", rc=1)
    assert exc.status_code == 500
    _assert_no_leak(str(exc.detail))


def test_health_failure_hides_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        tts.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr=LEAKY_STDERR),
    )
    data = tts.LocalTTSSidecarManager().health()
    assert data["ok"] is False
    assert data["error_code"] == "TTS_SIDECAR_HEALTH_FAILED"
    _assert_no_leak(json.dumps(data, ensure_ascii=False))


def test_health_timeout_is_handled(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_a: Any, **_k: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd="tts_sidecar", timeout=15)

    monkeypatch.setattr(tts.subprocess, "run", _boom)
    data = tts.LocalTTSSidecarManager().health()
    assert data["ok"] is False
    _assert_no_leak(json.dumps(data, ensure_ascii=False))


def test_ffmpeg_failure_hides_stderr(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(voice, "detect_ffmpeg", lambda: {"ffmpeg_path": "ffmpeg"})
    monkeypatch.setattr(
        voice.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr=LEAKY_STDERR),
    )
    with pytest.raises(HTTPException) as err:
        voice._ffmpeg_process_wav(tmp_path / "in.wav", tmp_path / "out.wav")
    assert err.value.status_code == 500
    _assert_no_leak(str(err.value.detail))
