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
from app.models.reference import Asset


class Storyboard(Base):
    __tablename__ = "storyboards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    current_version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    scenes: Mapped[list[Scene]] = relationship(
        back_populates="storyboard",
        cascade="all, delete-orphan",
        order_by="Scene.scene_order.asc()",
    )
    versions: Mapped[list[StoryboardVersion]] = relationship(
        back_populates="storyboard",
        cascade="all, delete-orphan",
        order_by="StoryboardVersion.version_no.desc()",
    )


class StoryboardVersion(Base):
    __tablename__ = "storyboard_versions"
    __table_args__ = (
        UniqueConstraint("storyboard_id", "version_no", name="uq_storyboard_version_no"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    storyboard_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("storyboards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scenes_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    generation_metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    storyboard: Mapped[Storyboard] = relationship(back_populates="versions")


class Scene(Base):
    __tablename__ = "scenes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    storyboard_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("storyboards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scene_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    narration_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    visual_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    shot_type: Mapped[str] = mapped_column(String(120), nullable=False, default="Trung cảnh")
    camera_angle: Mapped[str] = mapped_column(String(120), nullable=False, default="Ngang tầm mắt")
    camera_movement: Mapped[str] = mapped_column(String(120), nullable=False, default="Tĩnh")
    subject_movement: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lighting: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    composition: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    mood: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    image_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    video_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    shot_plan_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT", index=True
    )
    selected_image_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    storyboard: Mapped[Storyboard] = relationship(back_populates="scenes")
    selected_image_asset: Mapped[Asset | None] = relationship(
        foreign_keys=[selected_image_asset_id]
    )


class ProjectBible(Base):
    __tablename__ = "project_bibles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    bible_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="CHARACTER", index=True
    )  # CHARACTER | LOCATION | VISUAL
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    attributes_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_reusable_library: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    spec_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reference_asset_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True
    )
    locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    reference_asset: Mapped[Asset | None] = relationship(
        foreign_keys=[reference_asset_id]
    )


class VisualCandidate(Base):
    __tablename__ = "visual_candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scene_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    bible_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("project_bibles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    reference_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="CANDIDATE", index=True
    )  # CANDIDATE | SELECTED | REJECTED
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    asset_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ILLUSTRATION"
    )
    style_blueprint_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    generation_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    usage_rights_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    asset: Mapped[Asset] = relationship(foreign_keys=[asset_id])
