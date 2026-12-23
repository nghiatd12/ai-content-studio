from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.entities import new_uuid, utcnow
from app.models.reference import Asset


class VideoTake(Base):
    __tablename__ = "video_takes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scene_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    take_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    thumbnail_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fps: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="READY", index=True
    )  # QUEUED | PROCESSING | READY | SELECTED | REJECTED | FAILED
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    billing_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SUBSCRIPTION_CREDITS"
    )  # SUBSCRIPTION_CREDITS | API_BILLING | EXTERNAL_PAID_CREDITS
    reference_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    asset: Mapped[Asset | None] = relationship(foreign_keys=[asset_id])
    thumbnail_asset: Mapped[Asset | None] = relationship(foreign_keys=[thumbnail_asset_id])


class AudioTrack(Base):
    __tablename__ = "audio_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scene_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    track_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="VOICEOVER", index=True
    )  # VOICEOVER | MUSIC | SFX | AMBIENCE
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    speaker_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    voice_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="local_upload")
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    transcript_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    volume_db: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    start_offset_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ducking_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    rights_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="READY")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    asset: Mapped[Asset | None] = relationship(foreign_keys=[asset_id])


class SubtitleTrack(Base):
    __tablename__ = "subtitle_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="vi")
    format: Mapped[str] = mapped_column(String(16), nullable=False, default="SRT")  # SRT | ASS
    content_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    burn_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    asset: Mapped[Asset | None] = relationship(foreign_keys=[asset_id])


class RenderOutput(Base):
    __tablename__ = "render_outputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    preset: Mapped[str] = mapped_column(String(64), nullable=False, default="16:9_1080P")
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False, default="16:9")
    target_width: Mapped[int] = mapped_column(Integer, nullable=False, default=1920)
    target_height: Mapped[int] = mapped_column(Integer, nullable=False, default=1080)
    fps: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    source_max_resolution: Mapped[str | None] = mapped_column(String(64), nullable=True)
    upscaled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    burn_subtitles: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audio_ducking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    transition_type: Mapped[str] = mapped_column(String(32), nullable=False, default="CUT")
    asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    thumbnail_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    video_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    audio_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    has_audio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ffmpeg_log: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUCCEEDED", index=True)
    timeline_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    asset: Mapped[Asset | None] = relationship(foreign_keys=[asset_id])
    thumbnail_asset: Mapped[Asset | None] = relationship(foreign_keys=[thumbnail_asset_id])


class FilmStoryBible(Base):
    __tablename__ = "film_story_bibles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    genre: Mapped[str] = mapped_column(String(64), nullable=False, default="SCI_FI")
    logline: Mapped[str] = mapped_column(Text, nullable=False, default="")
    premise: Mapped[str] = mapped_column(Text, nullable=False, default="")
    theme: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    world_setting: Mapped[str] = mapped_column(Text, nullable=False, default="")
    plot_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    acts_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    ending_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    aspect_ratio_style: Mapped[str] = mapped_column(String(32), nullable=False, default="16:9")
    director_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class ContinuityIssue(Base):
    __tablename__ = "continuity_issues"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scene_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="CHARACTER")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="WARNING")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_fix: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
