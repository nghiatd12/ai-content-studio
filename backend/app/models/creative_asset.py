from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.entities import new_uuid, utcnow
from app.models.reference import Asset


class CreativeAsset(Base):
    """Free Creative Asset Library entry with full Image Provider Metadata,
    Inkscape SVG / Krita Raster handoff fields, Character/Environment Studio linkage,
    and Image QA audit trail. Never auto-declares commercial rights."""

    __tablename__ = "creative_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bible_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("project_bibles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scene_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("scenes.id", ondelete="SET NULL"), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    # CHARACTER | CHARACTER_SHEET | EXPRESSION | POSE | ENVIRONMENT_BG | ENVIRONMENT_MG | ENVIRONMENT_FG | OBJECT | PROP | ILLUSTRATION
    asset_role: Mapped[str] = mapped_column(String(32), nullable=False, default="ILLUSTRATION", index=True)
    # IMPORTED_AI_IMAGE | PROGRAMMATIC_SVG | INKSCAPE_SVG | KRITA_RASTER | USER_UPLOAD | LOCAL_ASSET
    asset_origin: Mapped[str] = mapped_column(String(32), nullable=False, default="USER_UPLOAD", index=True)

    # Full Image Provider Metadata
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="user_upload", index=True)
    provider_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="FREE_LOCAL"
    )  # FREE_LOCAL | FREE_WEB_MANUAL | SUBSCRIPTION_INCLUDED | PAID_DISABLED
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reference_asset_ids_json: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    creation_method: Mapped[str] = mapped_column(
        String(16), nullable=False, default="MANUAL"
    )  # MANUAL | API | LOCAL
    license_note: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Chưa xác minh quyền thương mại — người dùng cần kiểm tra điều khoản công cụ tạo ảnh gốc.",
    )
    # UNVERIFIED | PERSONAL_ONLY | ALLOWED_WITH_ATTRIBUTION | COMMERCIAL_VERIFIED
    commercial_usage_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNVERIFIED"
    )
    aspect_ratio: Mapped[str] = mapped_column(String(32), nullable=False, default="9:16")
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    has_transparency: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Character & Environment Studio tags
    expression_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pose_tag: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lighting_variant: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NEUTRAL"
    )  # NEUTRAL | DAY | SUNSET | NIGHT
    svg_layers_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approval_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="DRAFT", index=True
    )  # DRAFT | APPROVED | REJECTED
    qa_report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    asset: Mapped[Asset] = relationship(foreign_keys=[asset_id])
