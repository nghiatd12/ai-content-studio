from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "AI Content Studio"
    app_version: str = "0.2.0"
    app_env: str = Field(default="development")
    app_host: str = Field(default="127.0.0.1")
    app_port: int = Field(default=8000)
    cors_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173"
    )

    database_url: str = Field(default="sqlite:///./data/ai_content_studio.db")
    storage_root: str = Field(default="./storage")

    gemini_api_key: str | None = Field(default=None)
    gemini_text_model: str = Field(default="gemini-3.1-flash-lite")
    gemini_video_model: str = Field(default="gemini-3.1-flash-lite")
    gemini_image_model: str = Field(default="gemini-3.1-flash-lite-image")
    gemini_veo_model: str = Field(default="veo-3.1-fast-generate-preview")
    gemini_tts_model: str = Field(default="gemini-3.8-flash-tts")
    gemini_lyria_model: str = Field(default="lyria-3.5")

    max_reference_upload_mb: int = Field(default=512)
    max_keyframes_per_video: int = Field(default=16)

    kling_access_key: str | None = Field(default=None)
    kling_secret_key: str | None = Field(default=None)
    elevenlabs_api_key: str | None = Field(default=None)
    mureka_api_key: str | None = Field(default=None)
    google_cloud_tts_credentials: str | None = Field(default=None)

    # Strict Free-Only Audio Policy (zero unexpected API billing)
    audio_mode: str = Field(default="FREE_ONLY")
    allow_paid_providers: bool = Field(default=False)
    allow_paid_api_calls: bool = Field(default=False)
    enable_auto_billing: bool = Field(default=False)
    # Gemini text / video-analysis billing declaration: FREE_TIER | PAID | UNKNOWN.
    # UNKNOWN (default) is treated as billable and blocked while FREE_ONLY is active.
    gemini_billing_tier: str = Field(default="UNKNOWN")
    local_piper_model_path: str | None = Field(default=None)

    worker_poll_interval_seconds: float = Field(default=2.0)
    max_generation_retries: int = Field(default=2)
    request_timeout_seconds: int = Field(default=120)

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_free_only_audio(self) -> bool:
        return (
            self.audio_mode.strip().upper() == "FREE_ONLY"
            or not self.allow_paid_providers
            or not self.allow_paid_api_calls
        )

    @property
    def resolved_storage_root(self) -> Path:
        raw = Path(self.storage_root)
        if raw.is_absolute():
            return raw
        return (REPO_ROOT / raw).resolve()

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite:///./"):
            rel = url.removeprefix("sqlite:///./")
            abs_path = (REPO_ROOT / rel).resolve()
            abs_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{abs_path.as_posix()}"
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///:memory:"):
            path_part = Path(url.removeprefix("sqlite:///"))
            path_part.parent.mkdir(parents=True, exist_ok=True)
        return url

    def get_env_secret(self, env_var: str) -> str | None:
        """Read secret from live environment or loaded settings without exposing raw values."""
        live = os.environ.get(env_var)
        if live and live.strip():
            return live.strip()
        attr_name = env_var.lower()
        val = getattr(self, attr_name, None)
        if isinstance(val, str) and val.strip():
            return val.strip()
        return None


def mask_secret(secret: str | None) -> str | None:
    """Return a safe masked preview of a secret, never the full key."""
    if not secret:
        return None
    cleaned = secret.strip()
    if len(cleaned) <= 8:
        return "••••"
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
