"""Add creative_assets table for Free Creative Asset & Audio Integration.

Revision ID: 0013_free_creative_asset_and_audio
Revises: 0012_m10_4_visual_diversity_engine
Create Date: 2026-12-24 15:45:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0013_free_creative_asset_and_audio"
down_revision = "0012_m10_4_visual_diversity_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "creative_assets" not in existing_tables:
        op.create_table(
            "creative_assets",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column(
                "project_id",
                sa.String(length=36),
                sa.ForeignKey("projects.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "asset_id",
                sa.String(length=36),
                sa.ForeignKey("assets.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "bible_id",
                sa.String(length=36),
                sa.ForeignKey("project_bibles.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "scene_id",
                sa.String(length=36),
                sa.ForeignKey("scenes.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("asset_role", sa.String(length=32), nullable=False, server_default="ILLUSTRATION"),
            sa.Column("asset_origin", sa.String(length=32), nullable=False, server_default="USER_UPLOAD"),
            sa.Column("provider", sa.String(length=64), nullable=False, server_default="user_upload"),
            sa.Column("provider_category", sa.String(length=32), nullable=False, server_default="FREE_LOCAL"),
            sa.Column("model", sa.String(length=128), nullable=True),
            sa.Column("source_url", sa.Text(), nullable=True),
            sa.Column("original_prompt", sa.Text(), nullable=False, server_default=""),
            sa.Column("reference_asset_ids_json", sa.JSON(), nullable=False),
            sa.Column("creation_method", sa.String(length=16), nullable=False, server_default="MANUAL"),
            sa.Column("license_note", sa.Text(), nullable=False, server_default=""),
            sa.Column("commercial_usage_status", sa.String(length=32), nullable=False, server_default="UNVERIFIED"),
            sa.Column("aspect_ratio", sa.String(length=32), nullable=False, server_default="9:16"),
            sa.Column("width", sa.Integer(), nullable=True),
            sa.Column("height", sa.Integer(), nullable=True),
            sa.Column("has_transparency", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("expression_tag", sa.String(length=64), nullable=True),
            sa.Column("pose_tag", sa.String(length=64), nullable=True),
            sa.Column("lighting_variant", sa.String(length=24), nullable=False, server_default="NEUTRAL"),
            sa.Column("svg_layers_json", sa.JSON(), nullable=False),
            sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("approval_status", sa.String(length=24), nullable=False, server_default="DRAFT"),
            sa.Column("qa_report_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_creative_assets_project_id", "creative_assets", ["project_id"])
        op.create_index("ix_creative_assets_asset_id", "creative_assets", ["asset_id"])
        op.create_index("ix_creative_assets_bible_id", "creative_assets", ["bible_id"])
        op.create_index("ix_creative_assets_scene_id", "creative_assets", ["scene_id"])
        op.create_index("ix_creative_assets_asset_role", "creative_assets", ["asset_role"])
        op.create_index("ix_creative_assets_asset_origin", "creative_assets", ["asset_origin"])
        op.create_index("ix_creative_assets_approval_status", "creative_assets", ["approval_status"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "creative_assets" in set(inspector.get_table_names()):
        op.drop_table("creative_assets")
