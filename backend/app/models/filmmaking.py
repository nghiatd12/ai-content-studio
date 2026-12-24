from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.entities import new_uuid, utcnow
from app.models.reference import Asset


class StyleBlueprint(Base):
    """Creative Memory: versioned, approved STYLE_BLUEPRINT.md + structured filmmaking JSON."""

    __tablename__ = "style_blueprints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    collection_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("style_collections.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", index=True
    )  # DRAFT | APPROVED
    blueprint_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    markdown_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    versions_history_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    source_reference_ids_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class CaptionTrack(Base):
    """Automatic & proofread caption pipeline storing words.json + captions.ass with timing provenance."""

    __tablename__ = "caption_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Phụ đề động tiếng Việt")
    preset: Mapped[str] = mapped_column(String(48), nullable=False, default="TIKTOK_BOLD_POP")
    grouping_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="GROUP_1_3_WORDS")
    timing_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default="AUDIO_ANALYSIS_DRAFT"
    )  # PROVIDER_SYNCED | AUDIO_ANALYSIS_DRAFT | USER_EDITED
    words_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    ass_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    highlighted_keywords_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    proofread_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT"
    )  # DRAFT | APPROVED
    original_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcript_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    words_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    ass_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    words_asset: Mapped[Asset | None] = relationship(foreign_keys=[words_asset_id])
    ass_asset: Mapped[Asset | None] = relationship(foreign_keys=[ass_asset_id])
