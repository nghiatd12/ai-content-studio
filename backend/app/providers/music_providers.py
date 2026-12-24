from __future__ import annotations

import base64
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.providers.base import ConnectionTestResult, ProviderError
from app.providers.music_base import (
    IMusicGenerationProvider,
    MusicGenerationRequestSpec,
    MusicGenerationResult,
    MusicProviderSpec,
)

SUPPORTED_MUSIC_GENRES = [
    "V-Pop / Modern Pop",
    "Ballad / Acoustic",
    "Lo-Fi Chill / Indie",
    "Synthwave / Cyber Pop",
    "Rap / Hip-Hop Việt",
    "EDM / Dance",
    "Cinematic Orchestral",
    "Rock / Pop-Rock",
]

GENRE_INSTRUMENTS: dict[str, list[str]] = {
    "V-Pop / Modern Pop": ["Electric piano", "Warm synth pad", "Crisp pop drums", "Clean electric guitar", "Deep sub bass"],
    "Ballad / Acoustic": ["Acoustic guitar fingerpicking", "Grand piano", "Soft string ensemble", "Light brushed percussion"],
    "Lo-Fi Chill / Indie": ["Rhodes keys", "Warm vinyl texture", "Soft lo-fi kick & snare", "Mellow bassline", "Ambient synth"],
    "Synthwave / Cyber Pop": ["Analog retro synths", "Arpeggiator bass", "Punchy 80s gated drums", "Neon lead melody"],
    "Rap / Hip-Hop Việt": ["808 bass", "Crisp trap hi-hats", "Atmospheric melody loop", "Tight snare"],
    "EDM / Dance": ["Supersaw lead synth", "Four-on-the-floor kick", "Build-up risers", "Punchy sidechain bass"],
    "Cinematic Orchestral": ["Cinematic strings", "French horns", "Taiko/orchestral percussion", "Ambient choir pad"],
    "Rock / Pop-Rock": ["Overdriven electric guitars", "Live acoustic drums", "Driving bass guitar", "Atmospheric keys"],
}

PAID_DISABLED_REASON = (
    "Đang bị khóa (PAID_DISABLED) theo chính sách FREE_ONLY "
    "(AUDIO_MODE=FREE_ONLY / ALLOW_PAID_PROVIDERS=false / ALLOW_PAID_API_CALLS=false). "
    "Cần chuyển sang Paid Mode nếu muốn sử dụng nhà cung cấp API trả phí."
)


def _assert_paid_allowed(provider_name: str) -> None:
    settings = get_settings()
    if settings.is_free_only_audio:
        raise ProviderError(
            "PAID_PROVIDER_DISABLED_IN_FREE_ONLY",
            f"Không thể chạy '{provider_name}': {PAID_DISABLED_REASON}",
            status_code=403,
        )


def build_manual_music_arrangement(
    *,
    title: str,
    genre: str,
    mood: str,
    vocal_style: str,
    tempo_bpm: int,
    musical_key: str,
    instrumental_only: bool,
    lyrics_text: str,
    custom_style_prompt: str = "",
) -> dict[str, Any]:
    instruments = GENRE_INSTRUMENTS.get(genre, GENRE_INSTRUMENTS["V-Pop / Modern Pop"])
    vocal_desc = (
        "Instrumental only (no vocals)"
        if instrumental_only
        else f"Vietnamese vocals: {vocal_style}, clear melodic phrasing, natural Vietnamese tonal pronunciation"
    )
    arrangement_description = (
        f"Bài hát '{title}' theo thể loại {genre}, cảm xúc {mood}, tốc độ {tempo_bpm} BPM, giọng {musical_key}. "
        f"Nhạc cụ gợi ý: {', '.join(instruments)}. "
        + ("Không lời (Instrumental)." if instrumental_only else f"Giọng hát: {vocal_style}.")
    )
    music_prompt = custom_style_prompt.strip() or (
        f"{genre}, {mood}, {tempo_bpm} BPM, key {musical_key}, "
        f"instruments: {', '.join(instruments[:4])}, {vocal_desc}, studio quality mix."
    )
    export_text = (
        f"=== AI CONTENT STUDIO — FREE MANUAL MUSIC HANDOFF ===\n"
        f"TITLE: {title}\n"
        f"GENRE: {genre} | MOOD: {mood} | TEMPO: {tempo_bpm} BPM | KEY: {musical_key}\n"
        f"INSTRUMENTS: {', '.join(instruments)}\n"
        f"VOCAL: {vocal_desc}\n\n"
        f"--- STYLE / MUSIC PROMPT ---\n{music_prompt}\n\n"
        f"--- ARRANGEMENT DESCRIPTION ---\n{arrangement_description}\n\n"
        f"--- STRUCTURED LYRICS ---\n{lyrics_text or '(Chưa có lời bài hát)'}\n\n"
        f"LƯU Ý BẢN QUYỀN: Nếu thử nghiệm trên Suno Free, chỉ dùng cho mục đích cá nhân/thử nghiệm phi thương mại theo điều khoản Suno."
    )
    return {
        "title": title,
        "genre": genre,
        "tempo_bpm": tempo_bpm,
        "mood": mood,
        "musical_key": musical_key,
        "suggested_instruments": instruments,
        "arrangement_description": arrangement_description,
        "music_prompt": music_prompt,
        "export_text": export_text,
        "external_web_tools": [
            {
                "name": "Suno (Web Free Trial — Phi thương mại)",
                "url": "https://suno.com",
                "note": "Thử nghiệm tạo bài hát tiếng Việt trực tiếp trên trình duyệt cá nhân. Không dùng Free Tier cho mục đích thương mại; không scraping/automation.",
            },
            {
                "name": "Google AI Studio (Sáng tác lời miễn phí)",
                "url": "https://aistudio.google.com",
                "note": "Dán prompt sáng tác lời nếu không gọi Gemini API trực tiếp, sau đó dán kết quả vào Trình chỉnh sửa lời.",
            },
        ],
    }


class ManualMusicProvider(IMusicGenerationProvider):
    """Primary Music Provider in FREE_ONLY phase (Human-in-the-loop web handoff + legal MP3/WAV import)."""

    def is_configured(self) -> bool:
        return True

    @property
    def spec(self) -> MusicProviderSpec:
        return MusicProviderSpec(
            provider_key="manual_music_provider",
            display_name="ManualMusicProvider (Chính — Miễn phí Handoff / Suno Free Web)",
            api_status="MANUAL_HANDOFF",
            cost_classification="FREE_WEB_MANUAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=False,
            download_allowed=True,
            api_available=False,
            supports_vocals=True,
            supports_instrumental=True,
            supports_vietnamese_lyrics=True,
            vietnamese_vocal_quality_note=(
                "Xuất lời tiếng Việt + Music Prompt + phối khí sang Suno Free web (thử nghiệm phi thương mại) "
                "hoặc công cụ web cá nhân, sau đó nhập tệp MP3/WAV hợp pháp về để phân tích DSP & đồng bộ Remotion. "
                "Không scraping, không browser automation."
            ),
            supports_word_timestamps=False,
            genres=SUPPORTED_MUSIC_GENRES,
            max_duration_sec=360,
            pricing_note="Miễn phí (FREE_WEB_MANUAL — không phát sinh phí API).",
            commercial_rights_note=(
                "Không dùng nội dung Suno Free Tier cho mục đích thương mại khi điều khoản không cho phép; "
                "chỉ dùng thương mại nếu bạn tạo trên gói trả phí hoặc tự sở hữu bản quyền."
            ),
            requires_paid_api=False,
            default_model="manual-web-handoff",
            is_configured=True,
            credential_env_var=None,
            external_url="https://suno.com",
        )

    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        raise ProviderError(
            "MANUAL_HANDOFF_REQUIRED",
            "ManualMusicProvider hoạt động theo quy trình miễn phí human-in-the-loop: "
            "hãy sao chép Prompt & Lời bài hát, mở công cụ tạo nhạc web bên ngoài rồi nhập tệp MP3/WAV hợp pháp vào ứng dụng.",
            status_code=400,
        )

    def test_connection(self) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True,
            status="ACTIVE_FREE",
            message="ManualMusicProvider đang hoạt động (FREE_WEB_MANUAL — không cần API key).",
        )


class LocalAudioProvider(IMusicGenerationProvider):
    """100% Local Free Audio Provider (MP3/WAV import, vocal/instrumental recordings, DSP waveform & metadata)."""

    def is_configured(self) -> bool:
        return True

    @property
    def spec(self) -> MusicProviderSpec:
        return MusicProviderSpec(
            provider_key="local_audio_provider",
            display_name="LocalAudioProvider (Nhập MP3/WAV · Bản thu Vocal/Instrumental cục bộ)",
            api_status="LOCAL_ONLY",
            cost_classification="FREE_LOCAL",
            is_active_in_current_mode=True,
            disabled_reason=None,
            is_free=True,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=False,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=False,
            supports_vocals=True,
            supports_instrumental=True,
            supports_vietnamese_lyrics=True,
            vietnamese_vocal_quality_note=(
                "100% cục bộ không cần API key: nhập MP3/WAV, bản thu giọng hát hoặc nhạc nền cá nhân, "
                "nghe thử và tự động phân tích sóng âm + nhịp beat bằng FFprobe & Librosa."
            ),
            supports_word_timestamps=False,
            genres=SUPPORTED_MUSIC_GENRES,
            max_duration_sec=1800,
            pricing_note="Miễn phí 100% cục bộ (FREE_LOCAL).",
            commercial_rights_note="Toàn quyền thương mại với tệp âm thanh bạn tự thu âm hoặc có giấy phép bản quyền tự do.",
            requires_paid_api=False,
            default_model="local-dsp-import",
            is_configured=True,
            credential_env_var=None,
            external_url=None,
        )

    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        raise ProviderError(
            "LOCAL_IMPORT_REQUIRED",
            "LocalAudioProvider dùng để nhập trực tiếp tệp MP3/WAV cục bộ (vocal hoặc instrumental) không cần gọi API.",
            status_code=400,
        )

    def test_connection(self) -> ConnectionTestResult:
        return ConnectionTestResult(
            ok=True,
            status="ACTIVE_FREE",
            message="LocalAudioProvider sẵn sàng (100% cục bộ, không cần API key).",
        )


class GoogleLyriaMusicProvider(IMusicGenerationProvider):
    """Official Google Lyria Music API — DISABLED in FREE_ONLY mode."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        settings = get_settings()
        self._api_key = api_key if api_key is not None else settings.gemini_api_key
        self._model = default_model or settings.gemini_lyria_model

    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    @property
    def spec(self) -> MusicProviderSpec:
        free_only = get_settings().is_free_only_audio
        return MusicProviderSpec(
            provider_key="google_lyria_music",
            display_name="Google Lyria Music API (Paid Tier — Đã tắt ở FREE_ONLY)",
            api_status="OFFICIAL_API",
            cost_classification="PAID_DISABLED" if free_only else "PAID_ENABLED",
            is_active_in_current_mode=not free_only,
            disabled_reason=PAID_DISABLED_REASON if free_only else None,
            is_free=False,
            requires_subscription=False,
            requires_prepaid_credits=False,
            requires_api_billing=True,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=True,
            supports_vocals=True,
            supports_instrumental=True,
            supports_vietnamese_lyrics=True,
            vietnamese_vocal_quality_note="Lưu trữ trong kiến trúc cho Paid Mode; bị khóa cứng ở chế độ FREE_ONLY.",
            supports_word_timestamps=False,
            genres=SUPPORTED_MUSIC_GENRES,
            max_duration_sec=240,
            pricing_note="Yêu cầu Paid API Billing — không sử dụng trong chế độ FREE_ONLY.",
            commercial_rights_note="Theo điều khoản Paid Gemini API / Vertex AI.",
            requires_paid_api=True,
            default_model=self._model,
            is_configured=self.is_configured(),
            credential_env_var="GEMINI_API_KEY",
        )

    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        _assert_paid_allowed("GoogleLyriaMusicProvider")
        if not self.is_configured():
            raise ProviderError(
                "PROVIDER_NOT_CONFIGURED",
                "Chưa cấu hình GEMINI_API_KEY cho Google Lyria Music API.",
                status_code=400,
            )
        from google import genai

        model_id = (req.model or self._model).strip()
        client = genai.Client(api_key=self._api_key, http_options={"api_version": "v1beta"})
        vocal_clause = (
            "Pure instrumental track, no vocals."
            if req.instrumental_only
            else f"Vietnamese singing vocals ({req.vocal_style}). Lyrics:\n{req.lyrics}"
        )
        prompt = f"Compose an original {req.genre} song '{req.title}', mood {req.mood}, {req.tempo_bpm} BPM. {req.style_prompt}. {vocal_clause}"
        try:
            response = client.models.generate_content(model=model_id, contents=prompt)
        except Exception as exc:
            raise ProviderError("LYRIA_GENERATION_FAILED", f"Google Lyria API lỗi: {str(exc)[:240]}", status_code=502) from exc

        audio_bytes: bytes | None = None
        mime_type = "audio/wav"
        for cand in getattr(response, "candidates", None) or []:
            content = getattr(cand, "content", None)
            for part in getattr(content, "parts", None) or []:
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    raw = inline.data
                    audio_bytes = base64.b64decode(raw) if isinstance(raw, str) else bytes(raw)
                    mime_type = getattr(inline, "mime_type", None) or "audio/wav"
                    break
            if audio_bytes:
                break
        if not audio_bytes:
            raise ProviderError("LYRIA_NO_AUDIO_RETURNED", "Google Lyria không trả về dữ liệu âm thanh.", status_code=502)
        return MusicGenerationResult(
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            file_extension=".mp3" if "mpeg" in mime_type else ".wav",
            provider="google_lyria_music",
            model=model_id,
            rights_note="Tạo bởi Google Lyria Paid API.",
        )

    def test_connection(self) -> ConnectionTestResult:
        if get_settings().is_free_only_audio:
            return ConnectionTestResult(ok=False, status="PAID_DISABLED", message=PAID_DISABLED_REASON)
        return ConnectionTestResult(
            ok=self.is_configured(),
            status="CONFIGURED" if self.is_configured() else "PENDING_CREDENTIALS",
            message="Cần Paid Tier Billing cho Google Lyria API.",
        )


class ElevenLabsMusicProvider(IMusicGenerationProvider):
    """Official ElevenLabs Music API — DISABLED in FREE_ONLY mode."""

    ENDPOINT = "https://api.elevenlabs.io/v1/music"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self._api_key = api_key if api_key is not None else settings.elevenlabs_api_key

    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    @property
    def spec(self) -> MusicProviderSpec:
        free_only = get_settings().is_free_only_audio
        return MusicProviderSpec(
            provider_key="elevenlabs_music",
            display_name="ElevenLabs Music API (Paid — Đã tắt ở FREE_ONLY)",
            api_status="OFFICIAL_API",
            cost_classification="PAID_DISABLED" if free_only else "PAID_ENABLED",
            is_active_in_current_mode=not free_only,
            disabled_reason=PAID_DISABLED_REASON if free_only else None,
            is_free=False,
            requires_subscription=True,
            requires_prepaid_credits=False,
            requires_api_billing=True,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=True,
            supports_vocals=True,
            supports_instrumental=True,
            supports_vietnamese_lyrics=True,
            vietnamese_vocal_quality_note="Lưu trữ kiến trúc cho Paid Mode; bị khóa cứng ở chế độ FREE_ONLY.",
            supports_word_timestamps=False,
            genres=SUPPORTED_MUSIC_GENRES,
            max_duration_sec=240,
            pricing_note="Yêu cầu gói trả phí / API Billing — không sử dụng trong chế độ FREE_ONLY.",
            commercial_rights_note="Chỉ có quyền thương mại trên gói trả phí.",
            requires_paid_api=True,
            default_model="music_v2",
            is_configured=self.is_configured(),
            credential_env_var="ELEVENLABS_API_KEY",
        )

    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        _assert_paid_allowed("ElevenLabsMusicProvider")
        if not self.is_configured():
            raise ProviderError("PROVIDER_NOT_CONFIGURED", "Chưa cấu hình ELEVENLABS_API_KEY.", status_code=400)
        prompt = f"{req.genre}, {req.mood}, {req.tempo_bpm} BPM. {req.style_prompt}."
        with httpx.Client(timeout=180.0) as http:
            resp = http.post(
                self.ENDPOINT,
                headers={"xi-api-key": self._api_key or "", "Content-Type": "application/json"},
                json={"prompt": prompt, "music_length_ms": max(10000, min(240000, req.duration_sec * 1000)), "force_instrumental": req.instrumental_only},
            )
        if resp.status_code >= 400:
            raise ProviderError("ELEVENLABS_API_ERROR", f"ElevenLabs HTTP {resp.status_code}", status_code=502)
        return MusicGenerationResult(
            audio_bytes=resp.content,
            mime_type=resp.headers.get("content-type", "audio/mpeg"),
            file_extension=".mp3",
            provider="elevenlabs_music",
            model="music_v2",
            rights_note="Tạo bởi ElevenLabs Music Paid API.",
        )

    def test_connection(self) -> ConnectionTestResult:
        if get_settings().is_free_only_audio:
            return ConnectionTestResult(ok=False, status="PAID_DISABLED", message=PAID_DISABLED_REASON)
        return ConnectionTestResult(ok=self.is_configured(), status="CONFIGURED" if self.is_configured() else "PENDING_CREDENTIALS", message="ElevenLabs Music API.")


class MurekaMusicProvider(IMusicGenerationProvider):
    """Official Mureka Music API — DISABLED in FREE_ONLY mode."""

    BASE_URL = "https://api.mureka.ai/v1"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self._api_key = api_key if api_key is not None else settings.mureka_api_key

    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    @property
    def spec(self) -> MusicProviderSpec:
        free_only = get_settings().is_free_only_audio
        return MusicProviderSpec(
            provider_key="mureka_music",
            display_name="Mureka Music API (Prepaid — Đã tắt ở FREE_ONLY)",
            api_status="OFFICIAL_API",
            cost_classification="PAID_DISABLED" if free_only else "PAID_ENABLED",
            is_active_in_current_mode=not free_only,
            disabled_reason=PAID_DISABLED_REASON if free_only else None,
            is_free=False,
            requires_subscription=False,
            requires_prepaid_credits=True,
            requires_api_billing=True,
            commercial_usage_allowed=True,
            download_allowed=True,
            api_available=True,
            supports_vocals=True,
            supports_instrumental=True,
            supports_vietnamese_lyrics=True,
            vietnamese_vocal_quality_note="Lưu trữ kiến trúc cho Paid Mode; bị khóa cứng ở chế độ FREE_ONLY.",
            supports_word_timestamps=False,
            genres=SUPPORTED_MUSIC_GENRES,
            max_duration_sec=240,
            pricing_note="Yêu cầu nạp Prepaid Credits — không sử dụng trong chế độ FREE_ONLY.",
            commercial_rights_note="Có quyền thương mại cho Paid API calls.",
            requires_paid_api=True,
            default_model="auto",
            is_configured=self.is_configured(),
            credential_env_var="MUREKA_API_KEY",
        )

    def generate_song(self, req: MusicGenerationRequestSpec) -> MusicGenerationResult:
        _assert_paid_allowed("MurekaMusicProvider")
        if not self.is_configured():
            raise ProviderError("PROVIDER_NOT_CONFIGURED", "Chưa cấu hình MUREKA_API_KEY.", status_code=400)
        endpoint = f"{self.BASE_URL}/instrumental/generate" if req.instrumental_only else f"{self.BASE_URL}/song/generate"
        payload: dict[str, Any] = {"model": req.model or "auto", "prompt": f"{req.genre}, {req.mood}, {req.tempo_bpm} BPM."}
        if not req.instrumental_only:
            payload["lyrics"] = req.lyrics
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        with httpx.Client(timeout=180.0) as http:
            start_resp = http.post(endpoint, headers=headers, json=payload)
            if start_resp.status_code >= 400:
                raise ProviderError("MUREKA_API_ERROR", f"Mureka HTTP {start_resp.status_code}", status_code=502)
            task_id = start_resp.json().get("id")
            if not task_id:
                raise ProviderError("MUREKA_INVALID_RESPONSE", "Mureka không trả về task id.")
            query_path = "instrumental" if req.instrumental_only else "song"
            audio_url = None
            for _ in range(45):
                time.sleep(3)
                q = http.get(f"{self.BASE_URL}/{query_path}/query/{task_id}", headers=headers)
                if q.status_code >= 400:
                    continue
                qdata = q.json()
                st = str(qdata.get("status", "")).lower()
                if st in ("succeeded", "completed"):
                    choices = qdata.get("choices") or []
                    if choices:
                        audio_url = choices[0].get("url") or choices[0].get("flac_url")
                    break
                if st in ("failed", "timeouted", "cancelled"):
                    raise ProviderError("MUREKA_TASK_FAILED", f"Mureka thất bại: {st}")
            if not audio_url:
                raise ProviderError("MUREKA_TIMEOUT", "Quá thời gian chờ Mureka.")
            dl = http.get(audio_url)
            dl.raise_for_status()
            return MusicGenerationResult(
                audio_bytes=dl.content,
                mime_type=dl.headers.get("content-type", "audio/mpeg"),
                file_extension=".mp3",
                provider="mureka_music",
                model=req.model or "auto",
                rights_note="Tạo bởi Mureka Paid API.",
            )

    def test_connection(self) -> ConnectionTestResult:
        if get_settings().is_free_only_audio:
            return ConnectionTestResult(ok=False, status="PAID_DISABLED", message=PAID_DISABLED_REASON)
        return ConnectionTestResult(ok=self.is_configured(), status="CONFIGURED" if self.is_configured() else "PENDING_CREDENTIALS", message="Mureka Music API.")


def get_music_provider(provider_key: str) -> IMusicGenerationProvider:
    mapping: dict[str, IMusicGenerationProvider] = {
        "manual_music_provider": ManualMusicProvider(),
        "manual_music_import": ManualMusicProvider(),  # backward-compatible alias
        "local_audio_provider": LocalAudioProvider(),
        "google_lyria_music": GoogleLyriaMusicProvider(),
        "elevenlabs_music": ElevenLabsMusicProvider(),
        "mureka_music": MurekaMusicProvider(),
    }
    if provider_key not in mapping:
        raise ProviderError(
            "UNKNOWN_MUSIC_PROVIDER",
            f"Không hỗ trợ nhà cung cấp tạo nhạc '{provider_key}'. "
            "Lưu ý: Không sử dụng TTS narration để giả lập giọng hát.",
            status_code=400,
        )
    return mapping[provider_key]


def list_active_music_provider_specs() -> list[MusicProviderSpec]:
    """Return ONLY active providers allowed under the current policy (FREE_ONLY -> ManualMusicProvider + LocalAudioProvider)."""
    all_specs = list_all_music_provider_specs()
    return [sp for sp in all_specs if sp.is_active_in_current_mode]


def list_disabled_paid_music_provider_specs() -> list[MusicProviderSpec]:
    """Return paid providers documented in architecture but disabled under FREE_ONLY."""
    all_specs = list_all_music_provider_specs()
    return [sp for sp in all_specs if not sp.is_active_in_current_mode]


def list_all_music_provider_specs() -> list[MusicProviderSpec]:
    return [
        ManualMusicProvider().spec,
        LocalAudioProvider().spec,
        GoogleLyriaMusicProvider().spec,
        ElevenLabsMusicProvider().spec,
        MurekaMusicProvider().spec,
    ]


# Backward compatibility alias
list_music_provider_specs = list_all_music_provider_specs
