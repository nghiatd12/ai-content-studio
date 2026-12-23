from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings, mask_secret
from app.core.storage import detect_ffmpeg
from app.models import ProviderCapability, ProviderConfig
from app.providers.base import (
    AudioGenerationProvider,
    ImageGenerationProvider,
    TextGenerationProvider,
    VideoAnalysisProvider,
    VideoGenerationProvider,
)
from app.providers.gemini_image import GeminiImageProvider
from app.providers.gemini_text import GeminiTextProvider
from app.providers.gemini_tts import GeminiTTSProvider
from app.providers.gemini_video import GeminiVideoAnalysisProvider
from app.providers.google_flow_manual import GOOGLE_FLOW_URL, GoogleFlowManualProvider
from app.providers.google_veo import (
    GeminiVideoApiProvider,
    GoogleVeoVideoProvider,
    KlingVideoApiProvider,
    KlingVideoProvider,
)

DEFAULT_PROVIDER_SEEDS: list[dict[str, Any]] = [
    {
        "provider_key": "gemini_text",
        "display_name": "Google Gemini (Kịch bản & Nghiên cứu)",
        "capability": ProviderCapability.TEXT.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": None,  # Populated from Settings.gemini_text_model
        "region": "global",
        "endpoint": "https://generativelanguage.googleapis.com",
        "credential_env_var": "GEMINI_API_KEY",
        "extra_config_json": {
            "sdk": "google-genai",
            "milestone": "M1",
            "description": "Tạo Content Brief, dàn ý, kịch bản có cấu trúc và biên tập từng phân đoạn qua SDK chính thức google-genai.",
        },
    },
    {
        "provider_key": "gemini_image",
        "display_name": "Google Gemini Image (Studio hình ảnh)",
        "capability": ProviderCapability.IMAGE.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": None,  # Populated from Settings.gemini_image_model
        "region": "global",
        "endpoint": "https://generativelanguage.googleapis.com",
        "credential_env_var": "GEMINI_API_KEY",
        "extra_config_json": {
            "sdk": "google-genai",
            "milestone": "M5",
            "description": "Tạo nhiều ứng viên hình ảnh và khung hình chủ đạo cho Studio hình ảnh qua SDK chính thức google-genai (hỗ trợ ảnh tham chiếu).",
        },
    },
    {
        "provider_key": "google_veo",
        "display_name": "Google Video API (Veo)",
        "capability": ProviderCapability.VIDEO.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": None,
        "region": "global",
        "endpoint": "https://generativelanguage.googleapis.com",
        "credential_env_var": "GEMINI_API_KEY",
        "extra_config_json": {
            "sdk": "google-genai",
            "milestone": "M6",
            "description": "Tạo video nhiều take theo phân cảnh (Text-to-Video / Image-to-Video) qua SDK chính thức google-genai.",
        },
    },
    {
        "provider_key": "google_flow_handoff",
        "display_name": "Google Flow Bridge (Google AI Pro Subscription)",
        "capability": ProviderCapability.VIDEO.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": "google-flow-subscription",
        "region": "local",
        "endpoint": GOOGLE_FLOW_URL,
        "credential_env_var": None,
        "extra_config_json": {
            "milestone": "M6 + Flow Bridge",
            "billing_source": "SUBSCRIPTION_CREDITS",
            "default_strategy": True,
            "description": "Quy trình tạo video chính cho gói Google AI Pro: xuất Flow Generation Package, mở https://labs.google/fx/tools/flow bằng tài khoản cá nhân và nhập lại MP4/Takeout ZIP (0 USD phí API).",
        },
    },
    {
        "provider_key": "kling_video",
        "display_name": "Kling Video API",
        "capability": ProviderCapability.VIDEO.value,
        "implementation_status": "PENDING_CREDENTIALS",
        "enabled": False,
        "default_model": None,
        "region": None,
        "endpoint": None,
        "credential_env_var": "KLING_ACCESS_KEY",
        "extra_config_json": {
            "milestone": "M6",
            "description": "Adapter sẵn sàng; chỉ kích hoạt khi người dùng cung cấp KLING_ACCESS_KEY & KLING_SECRET_KEY hợp lệ.",
        },
    },
    {
        "provider_key": "vietnamese_tts",
        "display_name": "Giọng đọc AI (Gemini TTS Tiếng Việt)",
        "capability": ProviderCapability.AUDIO.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": None,
        "region": "global",
        "endpoint": "https://generativelanguage.googleapis.com",
        "credential_env_var": "GEMINI_API_KEY",
        "extra_config_json": {
            "sdk": "google-genai",
            "milestone": "M7",
            "description": "Tổng hợp giọng đọc tiếng Việt (đơn giọng & đa nhân vật) qua Gemini TTS API (response_modalities=['AUDIO']).",
        },
    },
    {
        "provider_key": "ffmpeg_local",
        "display_name": "FFmpeg Local Engine",
        "capability": ProviderCapability.LOCAL_RENDER.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": "local-binary",
        "region": "local",
        "endpoint": "local://ffmpeg",
        "credential_env_var": None,
        "extra_config_json": {
            "milestone": "M2 & M7",
            "description": "Đang hoạt động cho M2 (FFprobe metadata, thumbnail, tách audio, phát hiện chuyển cảnh/keyframe) và M7 (render video).",
        },
    },
    {
        "provider_key": "gemini_video_analysis",
        "display_name": "Google Gemini (Phân tích Video Đa phương thức)",
        "capability": ProviderCapability.TRANSCRIPTION.value,
        "implementation_status": "IMPLEMENTED",
        "enabled": True,
        "default_model": None,
        "region": "global",
        "endpoint": "https://generativelanguage.googleapis.com",
        "credential_env_var": "GEMINI_API_KEY",
        "extra_config_json": {
            "sdk": "google-genai",
            "milestone": "M2",
            "description": "Phân tích đa phương thức video, lời thoại, nhịp dựng, góc máy và bài học sáng tạo qua Gemini Files API.",
        },
    },
]


def ensure_default_providers(db: Session) -> list[ProviderConfig]:
    settings = get_settings()
    existing = {p.provider_key: p for p in db.query(ProviderConfig).all()}
    created_any = False

    for seed in DEFAULT_PROVIDER_SEEDS:
        key = seed["provider_key"]
        if key not in existing:
            default_model = seed["default_model"]
            if key == "gemini_text":
                default_model = settings.gemini_text_model
            elif key == "gemini_video_analysis":
                default_model = settings.gemini_video_model
            elif key == "gemini_image":
                default_model = settings.gemini_image_model
            elif key == "google_veo":
                default_model = settings.gemini_veo_model
            elif key == "vietnamese_tts":
                default_model = settings.gemini_tts_model
            row = ProviderConfig(
                provider_key=key,
                display_name=seed["display_name"],
                capability=seed["capability"],
                implementation_status=seed["implementation_status"],
                enabled=seed["enabled"],
                default_model=default_model,
                region=seed["region"],
                endpoint=seed["endpoint"],
                credential_env_var=seed["credential_env_var"],
                extra_config_json=seed["extra_config_json"],
            )
            db.add(row)
            existing[key] = row
            created_any = True
        elif existing[key].implementation_status != seed["implementation_status"]:
            row = existing[key]
            row.display_name = seed["display_name"]
            row.implementation_status = seed["implementation_status"]
            row.enabled = seed["enabled"]
            row.endpoint = seed["endpoint"]
            row.credential_env_var = seed["credential_env_var"]
            if key == "gemini_image" and not row.default_model:
                row.default_model = settings.gemini_image_model
            elif key == "google_veo" and not row.default_model:
                row.default_model = settings.gemini_veo_model
            elif key == "vietnamese_tts" and not row.default_model:
                row.default_model = settings.gemini_tts_model
            row.extra_config_json = seed["extra_config_json"]
            created_any = True
        else:
            # Upgrade retired legacy model IDs in existing SQLite DBs to current live defaults
            row = existing[key]
            if key == "gemini_text" and row.default_model in (None, "gemini-2.5-flash"):
                row.default_model = settings.gemini_text_model
                created_any = True
            elif key == "gemini_video_analysis" and row.default_model in (None, "gemini-2.5-flash"):
                row.default_model = settings.gemini_video_model
                created_any = True
            elif key == "gemini_image" and row.default_model in (None, "gemini-2.5-flash-image"):
                row.default_model = settings.gemini_image_model
                created_any = True
            elif key == "vietnamese_tts" and row.default_model in (None, "gemini-2.5-flash-preview-tts"):
                row.default_model = settings.gemini_tts_model
                created_any = True

    if created_any:
        db.commit()
    return db.query(ProviderConfig).order_by(ProviderConfig.capability.asc(), ProviderConfig.display_name.asc()).all()


def resolve_provider_credential_status(config: ProviderConfig) -> tuple[bool, str | None]:
    if config.provider_key == "ffmpeg_local":
        ffmpeg_info = detect_ffmpeg()
        return bool(ffmpeg_info["available"]), str(ffmpeg_info["ffmpeg_path"]) if ffmpeg_info["ffmpeg_path"] else None
    if config.provider_key == "google_flow_handoff":
        return True, "Quy trình thủ công cục bộ (không cần API key)"
    if not config.credential_env_var:
        return False, None
    secret = get_settings().get_env_secret(config.credential_env_var)
    return bool(secret), mask_secret(secret)


def get_text_provider(db: Session) -> TextGenerationProvider:
    config = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.provider_key == "gemini_text")
        .first()
    )
    default_model = config.default_model if config and config.default_model else get_settings().gemini_text_model
    return GeminiTextProvider(default_model=default_model)


def get_video_analysis_provider(db: Session) -> VideoAnalysisProvider:
    config = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.provider_key == "gemini_video_analysis")
        .first()
    )
    default_model = config.default_model if config and config.default_model else get_settings().gemini_video_model
    return GeminiVideoAnalysisProvider(default_model=default_model)


def get_image_provider(db: Session) -> ImageGenerationProvider:
    config = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.provider_key == "gemini_image")
        .first()
    )
    default_model = config.default_model if config and config.default_model else get_settings().gemini_image_model
    return GeminiImageProvider(default_model=default_model)


def get_video_provider(db: Session, provider_key: str = "google_veo") -> VideoGenerationProvider:
    if provider_key in ("google_flow_manual", "google_flow_handoff"):
        return GoogleFlowManualProvider()
    if provider_key == "kling_video":
        return KlingVideoApiProvider()
    config = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.provider_key == "google_veo")
        .first()
    )
    default_model = config.default_model if config and config.default_model else get_settings().gemini_veo_model
    return GeminiVideoApiProvider(default_model=default_model)


def get_audio_provider(db: Session) -> AudioGenerationProvider:
    config = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.provider_key == "vietnamese_tts")
        .first()
    )
    default_model = config.default_model if config and config.default_model else get_settings().gemini_tts_model
    return GeminiTTSProvider(default_model=default_model)
