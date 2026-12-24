from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.entities import new_uuid, utcnow


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    relative_path: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class ReferenceVideo(Base):
    __tablename__ = "reference_videos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="LOCAL", index=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    creator_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    embed_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    local_media_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    thumbnail_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    audio_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )

    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fps: Mapped[float | None] = mapped_column(Float, nullable=True)
    video_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    audio_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    has_audio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    rights_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingest_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="IMPORTED", index=True
    )
    analysis_modules_json: Mapped[dict[str, bool]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    local_media_asset: Mapped[Asset | None] = relationship(
        foreign_keys=[local_media_asset_id]
    )
    thumbnail_asset: Mapped[Asset | None] = relationship(
        foreign_keys=[thumbnail_asset_id]
    )
    audio_asset: Mapped[Asset | None] = relationship(
        foreign_keys=[audio_asset_id]
    )
    transcript: Mapped[VideoTranscript | None] = relationship(
        back_populates="reference_video", uselist=False, cascade="all, delete-orphan"
    )
    keyframes: Mapped[list[Keyframe]] = relationship(
        back_populates="reference_video",
        cascade="all, delete-orphan",
        order_by="Keyframe.timestamp_ms.asc()",
    )
    analyses: Mapped[list[VideoAnalysis]] = relationship(
        back_populates="reference_video",
        cascade="all, delete-orphan",
        order_by="VideoAnalysis.created_at.desc()",
    )


class VideoTranscript(Base):
    __tablename__ = "video_transcripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    reference_video_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("reference_videos.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False, default="vi")
    full_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="gemini_multimodal")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    reference_video: Mapped[ReferenceVideo] = relationship(back_populates="transcript")
    segments: Mapped[list[TranscriptSegment]] = relationship(
        back_populates="transcript",
        cascade="all, delete-orphan",
        order_by="TranscriptSegment.start_ms.asc()",
    )


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    transcript_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("video_transcripts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    speaker: Mapped[str | None] = mapped_column(String(64), nullable=True)

    transcript: Mapped[VideoTranscript] = relationship(back_populates="segments")


class Keyframe(Base):
    __tablename__ = "keyframes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    reference_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    timestamp_ms: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    scene_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    image_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    reference_video: Mapped[ReferenceVideo] = relationship(back_populates="keyframes")
    asset: Mapped[Asset] = relationship()


class VideoAnalysis(Base):
    __tablename__ = "video_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    reference_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    analysis_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    enabled_modules_json: Mapped[dict[str, bool]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    video_md_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    shot_breakdown_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    overall_confidence_label: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OBSERVED"
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUCCEEDED")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    reference_video: Mapped[ReferenceVideo] = relationship(back_populates="analyses")
    segments: Mapped[list[VideoAnalysisSegment]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        order_by="VideoAnalysisSegment.start_ms.asc()",
    )
    insights: Mapped[list[CreativeInsight]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan",
        order_by="CreativeInsight.created_at.asc()",
    )


class VideoAnalysisSegment(Base):
    __tablename__ = "video_analysis_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    segment_role: Mapped[str] = mapped_column(String(64), nullable=False, default="BODY")
    transcript_excerpt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    visual_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    camera_angle: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    camera_movement: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    editing_technique: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    audio_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    creative_lesson: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[str] = mapped_column(String(32), nullable=False, default="OBSERVED")
    keyframe_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("keyframes.id", ondelete="SET NULL"), nullable=True
    )
    evidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    analysis: Mapped[VideoAnalysis] = relationship(back_populates="segments")
    keyframe: Mapped[Keyframe | None] = relationship()


class CreativeInsight(Base):
    __tablename__ = "creative_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    analysis_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("video_analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reference_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    finding: Mapped[str] = mapped_column(Text, nullable=False)
    lesson: Mapped[str] = mapped_column(Text, nullable=False)
    insight_type: Mapped[str] = mapped_column(String(32), nullable=False, default="OBSERVED")
    confidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    keyframe_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("keyframes.id", ondelete="SET NULL"), nullable=True
    )
    prompt_fragment: Mapped[str | None] = mapped_column(Text, nullable=True)
    selected_for_kb: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    analysis: Mapped[VideoAnalysis] = relationship(back_populates="insights")
    keyframe: Mapped[Keyframe | None] = relationship()
