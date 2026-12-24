"""FREE_ONLY fail-closed guard for Gemini text generation and video analysis.

No real API is called: `google.genai` is replaced by a recording fake, and the
tests assert the fake client is never even constructed when a call is blocked.
"""
from __future__ import annotations

import sys
import types as pytypes
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

import app.providers.cost_guard as cost_guard
from app.core.config import Settings
from app.providers.base import ProviderError
from app.providers.cost_guard import evaluate_gemini_call, normalize_billing_tier
from app.providers.gemini_text import GeminiTextProvider
from app.providers.gemini_video import GeminiVideoAnalysisProvider

FAKE_KEY = "test-key-not-real"


class _Out(BaseModel):
    ok: bool


class _Recorder:
    def __init__(self) -> None:
        self.clients: list[dict[str, Any]] = []
        self.calls: list[str] = []


@pytest.fixture()
def fake_genai(monkeypatch: pytest.MonkeyPatch) -> _Recorder:
    rec = _Recorder()

    class _Models:
        def generate_content(self, **_kw: Any) -> Any:
            rec.calls.append("models.generate_content")
            return pytypes.SimpleNamespace(text='{"ok": true}', parsed=_Out(ok=True), usage_metadata=None)

        def list(self) -> list[Any]:
            rec.calls.append("models.list")
            return [pytypes.SimpleNamespace(name="models/gemini-test", supported_actions=["generateContent"])]

    class _Files:
        def upload(self, **_kw: Any) -> Any:
            rec.calls.append("files.upload")
            raise AssertionError("files.upload must not be reached in tests")

    class _Client:
        def __init__(self, **kw: Any) -> None:
            rec.clients.append(kw)
            self.models = _Models()
            self.files = _Files()

    fake_types = pytypes.SimpleNamespace(GenerateContentConfig=lambda **kw: kw)
    fake_module = pytypes.ModuleType("google.genai")
    fake_module.Client = _Client  # type: ignore[attr-defined]
    fake_module.types = fake_types  # type: ignore[attr-defined]

    import google

    monkeypatch.setitem(sys.modules, "google.genai", fake_module)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)  # type: ignore[arg-type]
    monkeypatch.setattr(google, "genai", fake_module, raising=False)
    return rec


def _settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "audio_mode": "FREE_ONLY",
        "allow_paid_providers": False,
        "allow_paid_api_calls": False,
        "gemini_billing_tier": "UNKNOWN",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


def _use(monkeypatch: pytest.MonkeyPatch, s: Settings) -> None:
    monkeypatch.setattr(cost_guard, "get_settings", lambda: s)


# ---- decision table ---------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [("free_tier", "FREE_TIER"), (" PAID ", "PAID"), ("", "UNKNOWN"), (None, "UNKNOWN"), ("maybe", "UNKNOWN")],
)
def test_normalize_billing_tier(raw: str | None, expected: str) -> None:
    assert normalize_billing_tier(raw) == expected


@pytest.mark.parametrize("tier", ["UNKNOWN", "PAID", "", "free", "garbage"])
def test_free_only_blocks_unless_free_tier_declared(tier: str) -> None:
    assert evaluate_gemini_call(_settings(gemini_billing_tier=tier)).allowed is False


def test_free_only_allows_declared_free_tier() -> None:
    d = evaluate_gemini_call(_settings(gemini_billing_tier="FREE_TIER"))
    assert d.allowed is True and d.reason == "FREE_TIER_DECLARED"


@pytest.mark.parametrize(
    "overrides",
    [
        {"audio_mode": "PAID_ALLOWED", "allow_paid_providers": True, "allow_paid_api_calls": False},
        {"audio_mode": "PAID_ALLOWED", "allow_paid_providers": False, "allow_paid_api_calls": True},
        {"audio_mode": "FREE_ONLY", "allow_paid_providers": True, "allow_paid_api_calls": True},
    ],
)
def test_partial_paid_flags_still_fail_closed(overrides: dict[str, Any]) -> None:
    assert evaluate_gemini_call(_settings(**overrides)).allowed is False


def test_all_paid_flags_enabled_allows() -> None:
    s = _settings(audio_mode="PAID_ALLOWED", allow_paid_providers=True, allow_paid_api_calls=True)
    assert evaluate_gemini_call(s).allowed is True


def test_default_settings_are_free_only_and_unknown_tier() -> None:
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.gemini_billing_tier == "UNKNOWN"
    assert s.is_free_only_audio is True


# ---- providers: blocked calls never construct a client ----------------------


@pytest.mark.parametrize("tier", ["UNKNOWN", "PAID"])
def test_text_generation_blocked_before_any_client(
    monkeypatch: pytest.MonkeyPatch, fake_genai: _Recorder, tier: str
) -> None:
    _use(monkeypatch, _settings(gemini_billing_tier=tier))
    with pytest.raises(ProviderError) as err:
        GeminiTextProvider(api_key=FAKE_KEY).generate_structured(
            system_instruction="s", prompt="p", response_schema=_Out
        )
    assert err.value.code == "PAID_API_BLOCKED_FREE_ONLY"
    assert err.value.status_code == 403
    assert FAKE_KEY not in (err.value.message + (err.value.detail or ""))
    assert fake_genai.clients == [] and fake_genai.calls == []


@pytest.mark.parametrize("tier", ["UNKNOWN", "PAID"])
def test_video_analysis_blocked_before_upload(
    monkeypatch: pytest.MonkeyPatch, fake_genai: _Recorder, tmp_path: Path, tier: str
) -> None:
    _use(monkeypatch, _settings(gemini_billing_tier=tier))
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"\x00" * 16)
    provider = GeminiVideoAnalysisProvider(api_key=FAKE_KEY)
    with pytest.raises(ProviderError) as err:
        provider._build_client()
    assert err.value.code == "PAID_API_BLOCKED_FREE_ONLY"
    assert fake_genai.clients == [] and "files.upload" not in fake_genai.calls


def test_text_generation_allowed_with_declared_free_tier_uses_mock(
    monkeypatch: pytest.MonkeyPatch, fake_genai: _Recorder
) -> None:
    _use(monkeypatch, _settings(gemini_billing_tier="FREE_TIER"))
    res = GeminiTextProvider(api_key=FAKE_KEY).generate_structured(
        system_instruction="s", prompt="p", response_schema=_Out
    )
    assert res.data.ok is True
    assert fake_genai.calls == ["models.generate_content"]


def test_connection_test_metadata_call_not_blocked(monkeypatch: pytest.MonkeyPatch, fake_genai: _Recorder) -> None:
    _use(monkeypatch, _settings(gemini_billing_tier="UNKNOWN"))
    result = GeminiTextProvider(api_key=FAKE_KEY).test_connection()
    assert result.ok is True
    assert fake_genai.calls == ["models.list"]


def test_missing_key_still_reports_not_configured(monkeypatch: pytest.MonkeyPatch, fake_genai: _Recorder) -> None:
    _use(monkeypatch, _settings(gemini_billing_tier="FREE_TIER"))
    with pytest.raises(ProviderError) as err:
        GeminiTextProvider(api_key="")._build_client()
    assert err.value.code == "PROVIDER_NOT_CONFIGURED"
    assert fake_genai.clients == []
