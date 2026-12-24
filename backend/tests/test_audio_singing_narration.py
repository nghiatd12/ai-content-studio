from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_text_provider_dep
from app.providers.base import (
    ConnectionTestResult,
    ProviderCapabilities,
    ProviderUsage,
    StructuredGenerationResult,
    TextGenerationProvider,
)
from app.providers.music_providers import get_music_provider
from app.schemas.music import LyricSectionItem, StructuredLyricsOutput


class FakeLyricsProvider(TextGenerationProvider):
    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_key="gemini_text",
            display_name="Mock Lyrics Composer",
            capability="TEXT",
            supports_structured_output=True,
        )

    def is_configured(self) -> bool:
        return True

    def test_connection(self, model: str | None = None) -> ConnectionTestResult:
        return ConnectionTestResult(ok=True, status="CONNECTED", message="OK")

    def generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema,
        model: str | None = None,
        temperature: float = 0.7,
    ) -> StructuredGenerationResult:
        parsed = StructuredLyricsOutput(
            suggested_title="Nhịp Đập Thành Phố Code",
            music_prompt="Modern upbeat V-Pop synthwave with warm electric guitar, crisp drums at 112 BPM, clear melodic Vietnamese vocals",
            musical_key="A Minor",
            suggested_bpm=112,
            sections=[
                LyricSectionItem(
                    section_id="verse-1",
                    label="Verse 1",
                    lines=[
                        "Bình minh thức giấc trên chuyến tàu đầu tiên",
                        "Ánh đèn thành phố sáng rực khung cửa kính",
                    ],
                ),
                LyricSectionItem(
                    section_id="chorus-1",
                    label="Chorus",
                    lines=[
                        "Từng dòng mã chạy theo nhịp đập con tim",
                        "Sáng tạo tương lai giữa trời đêm công nghệ",
                    ],
                ),
            ],
            originality_note="Sáng tác hoàn toàn mới, không sao chép nghệ sĩ khác.",
        )
        return StructuredGenerationResult(
            data=parsed,
            model=model or "mock-gemini-lyrics",
            provider="gemini_text",
            usage=ProviderUsage(input_tokens=120, output_tokens=160, total_tokens=280),
            raw_text=parsed.model_dump_json(),
        )


def _make_rhythmic_wav(path: Path, duration_sec: float = 4.0, bpm: float = 120.0) -> None:
    """Create a real WAV file with rhythmic beat pulses so DSP waveform + beat marker detection is verified."""
    sr = 22050
    total = int(duration_sec * sr)
    beat_period = 60.0 / bpm
    buf = bytearray()
    for i in range(total):
        t = i / sr
        phase = t % beat_period
        kick = math.exp(-phase * 24.0) * math.sin(2.0 * math.pi * 110.0 * t)
        pad = 0.25 * math.sin(2.0 * math.pi * 330.0 * t)
        val = max(-0.9, min(0.9, 0.65 * kick + pad))
        buf.extend(struct.pack("<h", int(val * 32767)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))


def test_audio_modes_lyrics_copyright_guard_dsp_timeline_and_remotion_sync(
    client: TestClient, tmp_path: Path
) -> None:
    prev = client.app.dependency_overrides.get(get_text_provider_dep)  # type: ignore[attr-defined]
    client.app.dependency_overrides[get_text_provider_dep] = lambda: FakeLyricsProvider()  # type: ignore[attr-defined]
    try:
        # 1. Create project explicitly in MUSIC_VIDEO mode (not forced to NARRATION!)
        proj = client.post(
            "/api/v1/projects",
            json={
                "title": "MV Thành Phố Công Nghệ",
                "aspect_ratio": "9:16",
                "platform": "TIKTOK",
                "target_duration_sec": 30,
                "audio_mode": "MUSIC_VIDEO",
                "brief": {"topic": "Bài hát về lập trình viên giữa thành phố tương lai"},
            },
        )
        assert proj.status_code == 201, proj.text
        assert proj.json()["audio_mode"] == "MUSIC_VIDEO"
        pid = proj.json()["id"]

        # Add 1 storyboard scene so Remotion sync has a scene
        client.post(
            f"/api/v1/projects/{pid}/storyboard/scenes",
            json={"title": "Cảnh mở đầu MV", "duration_sec": 4, "narration_text": ""},
        )

        # 2. Verify FREE_ONLY policy & active vs PAID_DISABLED provider registry (no TTS faking singing)
        ws = client.get(f"/api/v1/projects/{pid}/music-studio")
        assert ws.status_code == 200
        ws_data = ws.json()
        assert ws_data["audio_mode"] == "MUSIC_VIDEO"

        policy = ws_data["free_only_policy"]
        assert policy["audio_mode"] == "FREE_ONLY"
        assert policy["allow_paid_providers"] is False
        assert policy["allow_paid_api_calls"] is False
        assert policy["enable_auto_billing"] is False
        assert policy["is_free_only"] is True

        active_keys = [p["provider_key"] for p in ws_data["music_providers"]]
        assert "manual_music_provider" in active_keys
        assert "local_audio_provider" in active_keys
        assert "google_lyria_music" not in active_keys
        assert "elevenlabs_music" not in active_keys
        assert "mureka_music" not in active_keys
        assert "gemini_tts" not in active_keys

        # Verify all 7 required transparency booleans on every active & disabled provider
        required_flags = (
            "is_free",
            "requires_subscription",
            "requires_prepaid_credits",
            "requires_api_billing",
            "commercial_usage_allowed",
            "download_allowed",
            "api_available",
        )
        for item in ws_data["music_providers"]:
            assert item["is_active_in_current_mode"] is True
            assert item["cost_classification"] in ("FREE_LOCAL", "FREE_WEB_MANUAL")
            for flag in required_flags:
                assert isinstance(item[flag], bool)

        disabled_keys = [p["provider_key"] for p in ws_data["disabled_paid_providers"]]
        assert "google_lyria_music" in disabled_keys
        assert "elevenlabs_music" in disabled_keys
        assert "mureka_music" in disabled_keys
        for item in ws_data["disabled_paid_providers"]:
            assert item["cost_classification"] == "PAID_DISABLED"
            assert item["is_active_in_current_mode"] is False
            assert item["is_free"] is False
            for flag in required_flags:
                assert isinstance(item[flag], bool)

        # Verify free narration providers (honest separation from singing)
        narration_map = {p["provider_key"]: p for p in ws_data["narration_providers"]}
        assert narration_map["manual_voice_recording"]["is_active_in_current_mode"] is True
        assert narration_map["manual_voice_recording"]["cost_classification"] == "FREE_LOCAL"
        assert narration_map["external_tts_manual_import"]["is_active_in_current_mode"] is True
        assert narration_map["external_tts_manual_import"]["cost_classification"] == "FREE_WEB_MANUAL"
        assert "local_tts_provider" in narration_map
        assert narration_map["local_tts_provider"]["cost_classification"] == "FREE_LOCAL"

        # Verify PAID_DISABLED providers are hard-blocked with HTTP 403 (zero API calls / zero billing)
        for paid_key in ("google_lyria_music", "elevenlabs_music", "mureka_music"):
            blocked = client.post(
                f"/api/v1/projects/{pid}/music-studio/generate-music",
                json={
                    "provider_key": paid_key,
                    "confirm_cost": True,
                    "confirm_original_rights": True,
                    "instrumental_only": True,
                },
            )
            assert blocked.status_code == 403, f"Expected 403 for {paid_key}, got {blocked.status_code}: {blocked.text}"
            assert "PAID_DISABLED" in blocked.text or "FREE_ONLY" in blocked.text

        # Verify TTS cannot be passed as a music provider
        bad_prov = client.post(
            f"/api/v1/projects/{pid}/music-studio/generate-music",
            json={
                "provider_key": "gemini_tts",
                "confirm_cost": True,
                "confirm_original_rights": True,
                "instrumental_only": True,
            },
        )
        assert bad_prov.status_code == 400

        # 2b. Verify Manual Lyrics Paste (FREE_LOCAL) parses Intro/Verse/Pre-Chorus/Chorus/Bridge/Outro
        pasted = client.post(
            f"/api/v1/projects/{pid}/music-studio/paste-lyrics",
            json={
                "title": "Bản Nháp Dán Thủ Công",
                "raw_lyrics_text": (
                    "[Intro]\nTiếng gõ phím vang giữa màn đêm yên tĩnh\n\n"
                    "[Verse 1]\nÁnh sáng màn hình soi từng dòng suy nghĩ\n\n"
                    "[Pre-Chorus]\nTừng nhịp trống chậm rãi lớn dần lên\n\n"
                    "[Chorus]\nCode chạy mượt mà theo giai điệu tự do\n\n"
                    "[Bridge]\nDừng lại một giây lắng nghe nhịp tim\n\n"
                    "[Outro]\nBình minh lên cùng ý tưởng mới"
                ),
            },
        )
        assert pasted.status_code == 200, pasted.text
        pasted_labels = [s["label"] for s in pasted.json()["lyrics_sections"]]
        assert pasted_labels == ["Intro", "Verse 1", "Pre-Chorus", "Chorus", "Bridge", "Outro"]

        # 2c. Verify ManualMusicProvider handoff package (FREE_WEB_MANUAL + Google AI Studio prompt)
        handoff = client.post(f"/api/v1/projects/{pid}/music-studio/build-handoff")
        assert handoff.status_code == 200, handoff.text
        hdata = handoff.json()
        assert hdata["cost_classification"] == "FREE_WEB_MANUAL"
        assert len(hdata["suggested_instruments"]) >= 3
        assert len(hdata["arrangement_description"]) > 20
        assert len(hdata["google_ai_studio_lyrics_prompt"]) > 40
        assert any("suno.com" in tool["url"] for tool in hdata["external_web_tools"])

        # 3. Copyright / artist imitation guard blocks mimicking named singers
        imitation = client.post(
            f"/api/v1/projects/{pid}/music-studio/generate-lyrics",
            json={
                "theme": "Hát giống giọng ca sĩ nổi tiếng X",
                "genre": "V-Pop / Modern Pop",
                "mood": "Sôi động",
                "vocal_style": "giống giọng ca sĩ nổi tiếng",
                "tempo_bpm": 112,
                "target_duration_sec": 45,
            },
        )
        assert imitation.status_code == 400

        # 4. Generate original Vietnamese lyrics + edit + approve
        gen = client.post(
            f"/api/v1/projects/{pid}/music-studio/generate-lyrics",
            json={
                "theme": "Một ngày sáng tạo công nghệ",
                "genre": "V-Pop / Modern Pop",
                "mood": "Truyền cảm hứng",
                "vocal_style": "Giọng nữ trong trẻo",
                "tempo_bpm": 112,
                "target_duration_sec": 45,
            },
        )
        assert gen.status_code == 200, gen.text
        song = gen.json()
        assert song["title"] == "Nhịp Đập Thành Phố Code"
        assert len(song["lyrics_sections"]) == 2
        assert song["lyrics_approval_status"] == "DRAFT"

        app_lyrics = client.post(
            f"/api/v1/projects/{pid}/music-studio/approve-lyrics",
            json={"user_note": "Lời bài hát tiếng Việt nguyên bản đạt yêu cầu"},
        )
        assert app_lyrics.status_code == 200
        assert app_lyrics.json()["lyrics_approval_status"] == "APPROVED"

        # 5. Import commercial song WAV -> automatic real DSP waveform + beat markers + honest AUDIO_ANALYSIS_DRAFT
        wav_path = tmp_path / "rhythmic_song.wav"
        _make_rhythmic_wav(wav_path, duration_sec=4.0, bpm=120.0)
        with wav_path.open("rb") as fh:
            imp = client.post(
                f"/api/v1/projects/{pid}/music-studio/import-music",
                data={
                    "audio_role": "SONG_FULL",
                    "title": "Nhịp Đập Thành Phố Code (Master)",
                    "rights_note": "Bản thu thương mại hợp pháp của người dùng",
                },
                files={"file": ("rhythmic_song.wav", fh, "audio/wav")},
            )
        assert imp.status_code == 201, imp.text
        imp_ws = imp.json()
        tl = imp_ws["song_project"]["timeline"]
        assert tl["timing_source"] == "AUDIO_ANALYSIS_DRAFT"
        assert tl["sample_rate"] == 22050
        assert tl["channels"] == 1
        assert tl["analyzer_engine"] is not None and "Librosa" in tl["analyzer_engine"]
        assert len(tl["waveform_peaks"]) >= 32
        assert len(tl["beat_markers_sec"]) >= 3
        assert len(tl["onset_markers_sec"]) >= 3
        assert len(tl["segments"]) >= 1
        assert tl["estimated_bpm"] is not None and tl["estimated_bpm"] > 60
        assert len(tl["lyrics_timings"]) == 4

        # 6. User manual timestamp refinement (sentence + word level) -> USER_EDITED
        edited_timings = tl["lyrics_timings"]
        edited_timings[0]["start_sec"] = 0.2
        edited_timings[0]["end_sec"] = 1.2
        edited_timings[0]["words"] = [
            {"word": "Bình", "start_sec": 0.2, "end_sec": 0.5},
            {"word": "minh", "start_sec": 0.5, "end_sec": 0.8},
        ]
        upd_tl = client.put(
            f"/api/v1/projects/{pid}/music-studio/timeline",
            json={
                "timing_source": "USER_EDITED",
                "lyrics_timings": edited_timings,
                "hybrid_segments": [
                    {"segment_id": "seg-1", "start_sec": 0.0, "end_sec": 2.0, "mode": "SINGING", "note": "Intro"},
                    {"segment_id": "seg-2", "start_sec": 2.0, "end_sec": 4.0, "mode": "NARRATION", "note": "Outro"},
                ],
            },
        )
        assert upd_tl.status_code == 200
        assert upd_tl.json()["song_project"]["timeline"]["timing_source"] == "USER_EDITED"

        # 7. Approve music & sync directly into Remotion (beat markers + waveform + lyrics cues + song_url)
        app_music = client.post(
            f"/api/v1/projects/{pid}/music-studio/approve-music",
            json={"user_note": "Duyệt bản nhạc master"},
        )
        assert app_music.status_code == 200
        assert app_music.json()["song_project"]["music_approval_status"] == "APPROVED"

        sync = client.post(f"/api/v1/projects/{pid}/music-studio/sync-to-remotion")
        assert sync.status_code == 200, sync.text
        rem_comp = sync.json()["composition"]
        assert rem_comp["audio_mode"] == "MUSIC_VIDEO"
        assert rem_comp["audio"]["song_url"].startswith("/api/v1/assets/")
        assert rem_comp["audio"]["voiceover_url"] is None  # TTS narration never overlays pure Music Video
        assert rem_comp["music_sync"]["enabled"] is True
        assert len(rem_comp["music_sync"]["beat_markers_sec"]) >= 3
        assert len(rem_comp["music_sync"]["lyrics_cues"]) == 4

        # 8. Switch audio mode cleanly to HYBRID and verify persistence
        hyb = client.patch(f"/api/v1/projects/{pid}/audio-mode", json={"audio_mode": "HYBRID"})
        assert hyb.status_code == 200
        assert hyb.json()["audio_mode"] == "HYBRID"
    finally:
        if prev is not None:
            client.app.dependency_overrides[get_text_provider_dep] = prev  # type: ignore[attr-defined]
        else:
            client.app.dependency_overrides.pop(get_text_provider_dep, None)  # type: ignore[attr-defined]


def test_real_remotion_music_video_beat_sync_and_karaoke_render(client: TestClient, tmp_path: Path) -> None:
    """Render a real 2.5s 1080x1920 Remotion Music Video with LyricsAnimation, KaraokeText, BeatSyncAnimation & MusicVisualizer."""
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "MV Karaoke Beat-Sync Test",
            "aspect_ratio": "9:16",
            "platform": "TIKTOK",
            "target_duration_sec": 15,
            "audio_mode": "MUSIC_VIDEO",
            "brief": {"topic": "Kiểm thử Remotion Karaoke tiếng Việt"},
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    client.post(
        f"/api/v1/projects/{pid}/storyboard/scenes",
        json={"title": "Đêm nhạc công nghệ", "duration_sec": 3, "narration_text": ""},
    )
    client.put(
        f"/api/v1/projects/{pid}/music-studio/lyrics",
        json={
            "title": "Đêm Nhạc Công Nghệ",
            "sections": [
                {
                    "section_id": "chorus-1",
                    "label": "Chorus",
                    "lines": ["Ánh sáng đêm neon vang lên giai điệu tiếng Việt"],
                }
            ],
        },
    )
    wav_path = tmp_path / "mv_beat.wav"
    _make_rhythmic_wav(wav_path, duration_sec=2.5, bpm=120.0)
    with wav_path.open("rb") as fh:
        imp = client.post(
            f"/api/v1/projects/{pid}/music-studio/import-music",
            data={"audio_role": "SONG_FULL", "rights_note": "Test audio tự tạo"},
            files={"file": ("mv_beat.wav", fh, "audio/wav")},
        )
    assert imp.status_code == 201
    sync = client.post(f"/api/v1/projects/{pid}/music-studio/sync-to-remotion")
    assert sync.status_code == 200

    render = client.post(
        f"/api/v1/projects/{pid}/remotion/render",
        json={
            "title": "MV Karaoke Beat-Sync 1080x1920",
            "aspect_ratio": "9:16",
            "fps": 30,
            "production_mode": "MOTION_GRAPHICS",
        },
    )
    assert render.status_code == 201, render.text
    r = render.json()
    assert r["status"] == "SUCCEEDED"
    assert r["render_engine"] == "REMOTION"
    assert r["target_width"] == 1080
    assert r["target_height"] == 1920
    assert r["has_audio"] is True
    assert r["audio_codec"] == "aac"
    assert r["size_bytes"] > 10_000
