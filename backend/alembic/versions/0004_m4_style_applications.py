"""Add M4 content_style_applications table linking generated projects to applied styles and techniques.

Revision ID: 0004_m4_style_applications
Revises: 0003_m3_creative_knowledge_base
Create Date: 2026-12-22 15:00:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_m4_style_applications"
down_revision: Union[str, None] = "0003_m3_creative_knowledge_base"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "content_style_applications",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("script_version_id", sa.String(length=36), nullable=True),
        sa.Column("collection_id", sa.String(length=36), nullable=True),
        sa.Column("technique_id", sa.String(length=36), nullable=True),
        sa.Column("application_mode", sa.String(length=32), nullable=False),
        sa.Column("technique_name", sa.String(length=255), nullable=False),
        sa.Column("style_name", sa.String(length=255), nullable=True),
        sa.Column("source_video_title", sa.String(length=255), nullable=True),
        sa.Column("applied_to_section", sa.String(length=255), nullable=False),
        sa.Column("how_applied", sa.Text(), nullable=False),
        sa.Column("evidence_timestamp_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["script_version_id"], ["script_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["collection_id"], ["style_collections.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["technique_id"], ["creative_techniques.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_csa_project_id", "content_style_applications", ["project_id"])
    op.create_index("ix_csa_collection_id", "content_style_applications", ["collection_id"])
    op.create_index("ix_csa_technique_id", "content_style_applications", ["technique_id"])


def downgrade() -> None:
    op.drop_table("content_style_applications")
