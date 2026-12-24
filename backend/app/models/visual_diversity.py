from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.entities import new_uuid, utcnow


class VisualCreativeBrief(Base):
    """M10.4 Creative Director structured Visual Creative Brief with versioned user approval."""

    __tablename__ = "visual_creative_briefs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    style_key: Mapped[str] = mapped_column(
        String(48), nullable=False, default="CINEMATIC_2_5D_ILLUSTRATION", index=True
    )
    style_blueprint_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("style_blueprints.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    input_context_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    brief_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    creative_memory_refs_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    look_dev_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    generation_source: Mapped[str] = mapped_column(
        String(48), nullable=False, default="STRUCTURED_LOCAL_DIRECTOR"
    )  # GEMINI_API | STRUCTURED_LOCAL_DIRECTOR
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", index=True
    )  # DRAFT | APPROVED
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
