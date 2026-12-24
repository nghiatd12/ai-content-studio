"""M10.4 Advanced Visual Quality & Diversity Engine: VisualCreativeBrief + VisualCandidate provenance fields

Revision ID: 0012_m10_4_visual_diversity_engine
Revises: 0011_m10_2_captions_review
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012_m10_4_visual_diversity_engine"
down_revision = "0011_m10_2_captions_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "visual_creative_briefs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "style_key",
            sa.String(length=48),
            nullable=False,
            server_default="CINEMATIC_2_5D_ILLUSTRATION",
        ),
        sa.Column(
            "style_blueprint_id",
            sa.String(length=36),
            sa.ForeignKey("style_blueprints.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("input_context_json", sa.JSON(), nullable=False),
        sa.Column("brief_json", sa.JSON(), nullable=False),
        sa.Column("creative_memory_refs_json", sa.JSON(), nullable=False),
        sa.Column("look_dev_json", sa.JSON(), nullable=False),
        sa.Column(
            "generation_source",
            sa.String(length=48),
            nullable=False,
            server_default="STRUCTURED_LOCAL_DIRECTOR",
        ),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_visual_creative_briefs_project_id", "visual_creative_briefs", ["project_id"])
    op.create_index("ix_visual_creative_briefs_style_key", "visual_creative_briefs", ["style_key"])
    op.create_index("ix_visual_creative_briefs_approval_status", "visual_creative_briefs", ["approval_status"])

    with op.batch_alter_table("visual_candidates") as batch_op:
        batch_op.add_column(
            sa.Column("asset_category", sa.String(length=32), nullable=False, server_default="ILLUSTRATION")
        )
        batch_op.add_column(sa.Column("style_blueprint_id", sa.String(length=36), nullable=True))
        batch_op.add_column(
            sa.Column("generation_version", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(sa.Column("usage_rights_note", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("revision_note", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("visual_candidates") as batch_op:
        batch_op.drop_column("revision_note")
        batch_op.drop_column("usage_rights_note")
        batch_op.drop_column("generation_version")
        batch_op.drop_column("style_blueprint_id")
        batch_op.drop_column("asset_category")

    op.drop_index("ix_visual_creative_briefs_approval_status", table_name="visual_creative_briefs")
    op.drop_index("ix_visual_creative_briefs_style_key", table_name="visual_creative_briefs")
    op.drop_index("ix_visual_creative_briefs_project_id", table_name="visual_creative_briefs")
    op.drop_table("visual_creative_briefs")
