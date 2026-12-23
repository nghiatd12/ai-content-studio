from __future__ import annotations

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.providers.base import (
    AudioGenerationProvider,
    ImageGenerationProvider,
    TextGenerationProvider,
    VideoAnalysisProvider,
    VideoGenerationProvider,
)
from app.providers.registry import (
    get_audio_provider,
    get_image_provider,
    get_text_provider,
    get_video_analysis_provider,
    get_video_provider,
)


def get_text_provider_dep(db: Session = Depends(get_db)) -> TextGenerationProvider:
    return get_text_provider(db)


def get_video_analysis_provider_dep(db: Session = Depends(get_db)) -> VideoAnalysisProvider:
    return get_video_analysis_provider(db)


def get_image_provider_dep(db: Session = Depends(get_db)) -> ImageGenerationProvider:
    return get_image_provider(db)


def get_video_provider_dep(db: Session = Depends(get_db)) -> VideoGenerationProvider:
    return get_video_provider(db)


def get_audio_provider_dep(db: Session = Depends(get_db)) -> AudioGenerationProvider:
    return get_audio_provider(db)
