from __future__ import annotations

from fastapi.testclient import TestClient


def test_voice_studio_isolated_local_tts_audio_qa_and_processing(client: TestClient) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Test Vietnamese Voice Studio", "topic": "Giọng đọc tiếng Việt miễn phí"},
    ).json()
    project_id = proj["id"]

    # 1. Sidecar health & memory check
    h = client.get("/api/v1/voice-studio/health")
    assert h.status_code == 200
    h_data = h.json()
    assert h_data["ok"] is True
    assert h_data["sidecar_mode"] == "ISOLATED_SUBPROCESS_LAZY_LOAD"
    assert h_data["packages"]["korvatts"]["installed"] is True
    assert h_data["packages"]["zerotts"]["installed"] is True

    # 2. Workspace exposes PRIMARY KorvaTTS, OPTIONAL ZeroTTS, Manual, and PAID_DISABLED
    ws = client.get(f"/api/v1/voice-studio/projects/{project_id}/workspace")
    assert ws.status_code == 200
    ws_data = ws.json()
    assert ws_data["free_only_policy"]["allow_paid_api_calls"] is False
    tiers = {p["provider_key"]: p["tier"] for p in ws_data["providers"]}
    assert tiers["korvatts_local"] == "PRIMARY"
    assert tiers["zerotts_local"] == "OPTIONAL"
    assert tiers["gemini_tts_api_paid"] == "PAID_DISABLED"

    # 3. Singing guard: TTS MUST reject intended_use=SINGING!
    bad_sing = client.post(
        f"/api/v1/voice-studio/projects/{project_id}/synthesize",
        json={
            "provider_key": "korvatts_local",
            "voice_id": "bao_kim",
            "text": "Hát một bài ca vui",
            "intended_use": "SINGING",
        },
    )
    assert bad_sing.status_code == 400

    # 4. Real local CPU WAV synthesis via KorvaTTS isolated sidecar
    synth = client.post(
        f"/api/v1/voice-studio/projects/{project_id}/synthesize",
        json={
            "provider_key": "korvatts_local",
            "voice_id": "bao_kim",
            "title": "Thuyết minh thử nghiệm KorvaTTS",
            "text": "Xin chào! Đây là giọng đọc tiếng Việt chạy hoàn toàn cục bộ trên CPU Windows với chi phí bằng không.",
            "speed": 1.02,
            "intended_use": "NARRATION",
            "auto_normalize": True,
        },
    )
    assert synth.status_code == 200, synth.text
    tr = synth.json()
    assert tr["provider"] == "korvatts_local"
    assert tr["duration_ms"] >= 2000
    assert tr["audio_url"]
    assert len(tr["waveform"]) == 64
    assert tr["qa_report"]["sample_rate_hz"] >= 22050
    assert tr["qa_report"]["clipped_samples"] == 0
    assert len(tr["qa_report"]["checks"]) == 7
    assert tr["sidecar_metrics"]["peak_rss_mb"] > 0

    # Download generated WAV bytes via asset route to confirm real audio file
    wav_resp = client.get(tr["audio_url"])
    assert wav_resp.status_code == 200
    assert wav_resp.content[:4] == b"RIFF"

    # 5. FFmpeg audio processing (trim + normalize + gentle denoise)
    proc = client.post(
        f"/api/v1/voice-studio/tracks/{tr['id']}/process",
        json={
            "trim_start_ms": 100,
            "trim_end_ms": 2200,
            "normalize_lufs": True,
            "target_lufs": -16.0,
            "noise_reduction": True,
        },
    )
    assert proc.status_code == 200, proc.text
    p_tr = proc.json()
    assert 1500 <= p_tr["duration_ms"] <= 2600

    # 6. Approve pronunciation review + check Audacity external handoff
    qa_ok = client.post(
        f"/api/v1/voice-studio/tracks/{tr['id']}/qa",
        json={"pronunciation_status": "APPROVED", "review_note": "Phát âm rõ dấu tiếng Việt."},
    )
    assert qa_ok.status_code == 200
    assert qa_ok.json()["approval_status"] == "APPROVED"
    assert qa_ok.json()["qa_report"]["pronunciation_status"] == "APPROVED"

    aud = client.get(f"/api/v1/voice-studio/tracks/{tr['id']}/audacity-handoff")
    assert aud.status_code == 200
    assert aud.json()["local_wav_path"].endswith(".wav")
