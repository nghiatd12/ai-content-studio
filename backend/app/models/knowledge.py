from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.entities import new_uuid, utcnow
from app.models.reference import Asset, CreativeInsight, Keyframe, ReferenceVideo, VideoAnalysis


class CreativeTechnique(Base):
    __tablename__ = "creative_techniques"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    when_to_use: Mapped[str] = mapped_column(Text, nullable=False, default="")
    do_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    dont_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Structured creative craft attributes (section 4.3 of Implementation Plan)
    camera_technique: Mapped[str] = mapped_column(Text, nullable=False, default="")
    shot_composition: Mapped[str] = mapped_column(Text, nullable=False, default="")
    camera_movement: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lighting: Mapped[str] = mapped_column(Text, nullable=False, default="")
    color_grading: Mapped[str] = mapped_column(Text, nullable=False, default="")
    editing_rhythm: Mapped[str] = mapped_column(Text, nullable=False, default="")
    transition_technique: Mapped[str] = mapped_column(Text, nullable=False, default="")
    storytelling_pattern: Mapped[str] = mapped_column(Text, nullable=False, default="")
    audio_pattern: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subtitle_treatment: Mapped[str] = mapped_column(Text, nullable=False, default="")

    prompt_fragment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    user_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    user_rating: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    # Strict provenance back to M2 Reference Video / Analysis / Insight / Keyframe
    source_reference_video_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("reference_videos.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source_analysis_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("video_analyses.id", ondelete="SET NULL"), nullable=True
    )
    source_insight_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("creative_insights.id", ondelete="SET NULL"), nullable=True
    )
    evidence_start_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_end_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_keyframe_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("keyframes.id", ondelete="SET NULL"), nullable=True
    )
    provenance_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    source_reference_video: Mapped[ReferenceVideo | None] = relationship(
        foreign_keys=[source_reference_video_id]
    )
    source_analysis: Mapped[VideoAnalysis | None] = relationship(
        foreign_keys=[source_analysis_id]
    )
    source_insight: Mapped[CreativeInsight | None] = relationship(
        foreign_keys=[source_insight_id]
    )
    evidence_keyframe: Mapped[Keyframe | None] = relationship(
        foreign_keys=[evidence_keyframe_id]
    )
    collection_links: Mapped[list[StyleCollectionTechnique]] = relationship(
        back_populates="technique", cascade="all, delete-orphan"
    )


class StyleCollection(Base):
    __tablename__ = "style_collections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="storytelling", index=True)
    cover_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    tags_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    user_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    user_rating: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    usage_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    cover_asset: Mapped[Asset | None] = relationship(foreign_keys=[cover_asset_id])
    technique_links: Mapped[list[StyleCollectionTechnique]] = relationship(
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="StyleCollectionTechnique.priority.desc()",
    )
    sources: Mapped[list[StyleSource]] = relationship(
        back_populates="collection",
        cascade="all, delete-orphan",
        order_by="StyleSource.created_at.desc()",
    )


class StyleCollectionTechnique(Base):
    __tablename__ = "style_collection_techniques"
    __table_args__ = (
        UniqueConstraint("collection_id", "technique_id", name="uq_style_collection_technique"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    collection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("style_collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    technique_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("creative_techniques.id", ondelete="CASCADE"), nullable=False, index=True
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    usage_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    collection: Mapped[StyleCollection] = relationship(back_populates="technique_links")
    technique: Mapped[CreativeTechnique] = relationship(back_populates="collection_links")


class StyleSource(Base):
    __tablename__ = "style_sources"
    __table_args__ = (
        UniqueConstraint("collection_id", "reference_video_id", name="uq_style_source_video"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    collection_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("style_collections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reference_video_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_videos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_role: Mapped[str] = mapped_column(String(120), nullable=False, default="Tham khảo chính")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    collection: Mapped[StyleCollection] = relationship(back_populates="sources")
    reference_video: Mapped[ReferenceVideo] = relationship()


class ContentStyleApplication(Base):
    __tablename__ = "content_style_applications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    script_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("script_versions.id", ondelete="SET NULL"), nullable=True
    )
    collection_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("style_collections.id", ondelete="SET NULL"), nullable=True, index=True
    )
    technique_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("creative_techniques.id", ondelete="SET NULL"), nullable=True, index=True
    )
    application_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="COMBINED")
    technique_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    style_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_video_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    applied_to_section: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    how_applied: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_timestamp_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
