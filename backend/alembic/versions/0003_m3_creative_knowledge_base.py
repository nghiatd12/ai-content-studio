"""Add M3 Creative Knowledge Base tables and SQLite FTS5 virtual search indexes.

Revision ID: 0003_m3_creative_knowledge_base
Revises: 0002_m2_reference_lab
Create Date: 2026-12-22 13:45:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_m3_creative_knowledge_base"
down_revision: Union[str, None] = "0002_m2_reference_lab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "creative_techniques",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("when_to_use", sa.Text(), nullable=False),
        sa.Column("do_notes", sa.Text(), nullable=False),
        sa.Column("dont_notes", sa.Text(), nullable=False),
        sa.Column("camera_technique", sa.Text(), nullable=False),
        sa.Column("shot_composition", sa.Text(), nullable=False),
        sa.Column("camera_movement", sa.Text(), nullable=False),
        sa.Column("lighting", sa.Text(), nullable=False),
        sa.Column("color_grading", sa.Text(), nullable=False),
        sa.Column("editing_rhythm", sa.Text(), nullable=False),
        sa.Column("transition_technique", sa.Text(), nullable=False),
        sa.Column("storytelling_pattern", sa.Text(), nullable=False),
        sa.Column("audio_pattern", sa.Text(), nullable=False),
        sa.Column("subtitle_treatment", sa.Text(), nullable=False),
        sa.Column("prompt_fragment", sa.Text(), nullable=False),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("user_notes", sa.Text(), nullable=False),
        sa.Column("user_rating", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("source_reference_video_id", sa.String(length=36), nullable=True),
        sa.Column("source_analysis_id", sa.String(length=36), nullable=True),
        sa.Column("source_insight_id", sa.String(length=36), nullable=True),
        sa.Column("evidence_start_ms", sa.Integer(), nullable=True),
        sa.Column("evidence_end_ms", sa.Integer(), nullable=True),
        sa.Column("evidence_keyframe_id", sa.String(length=36), nullable=True),
        sa.Column("provenance_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_reference_video_id"], ["reference_videos.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_analysis_id"], ["video_analyses.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_insight_id"], ["creative_insights.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["evidence_keyframe_id"], ["keyframes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_creative_techniques_name", "creative_techniques", ["name"])
    op.create_index("ix_creative_techniques_category", "creative_techniques", ["category"])
    op.create_index("ix_creative_techniques_is_archived", "creative_techniques", ["is_archived"])
    op.create_index("ix_creative_techniques_source_ref", "creative_techniques", ["source_reference_video_id"])
    op.create_index("ix_creative_techniques_created_at", "creative_techniques", ["created_at"])

    op.create_table(
        "style_collections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("cover_asset_id", sa.String(length=36), nullable=True),
        sa.Column("tags_json", sa.JSON(), nullable=False),
        sa.Column("user_notes", sa.Text(), nullable=False),
        sa.Column("user_rating", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["cover_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_style_collections_name", "style_collections", ["name"])
    op.create_index("ix_style_collections_category", "style_collections", ["category"])
    op.create_index("ix_style_collections_is_archived", "style_collections", ["is_archived"])
    op.create_index("ix_style_collections_created_at", "style_collections", ["created_at"])

    op.create_table(
        "style_collection_techniques",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("collection_id", sa.String(length=36), nullable=False),
        sa.Column("technique_id", sa.String(length=36), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("usage_notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["style_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["technique_id"], ["creative_techniques.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "technique_id", name="uq_style_collection_technique"),
    )
    op.create_index("ix_sct_collection_id", "style_collection_techniques", ["collection_id"])
    op.create_index("ix_sct_technique_id", "style_collection_techniques", ["technique_id"])

    op.create_table(
        "style_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("collection_id", sa.String(length=36), nullable=False),
        sa.Column("reference_video_id", sa.String(length=36), nullable=False),
        sa.Column("source_role", sa.String(length=120), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["style_collections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reference_video_id"], ["reference_videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id", "reference_video_id", name="uq_style_source_video"),
    )
    op.create_index("ix_style_sources_collection_id", "style_sources", ["collection_id"])
    op.create_index("ix_style_sources_reference_video_id", "style_sources", ["reference_video_id"])

    # SQLite FTS5 virtual tables for full-text Vietnamese-friendly search (diacritic-insensitive)
    op.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS creative_techniques_fts USING fts5(
            technique_id UNINDEXED,
            name,
            category,
            explanation,
            when_to_use,
            craft_details,
            prompt_fragment,
            tags,
            user_notes,
            tokenize = 'unicode61 remove_diacritics 2'
        );
        """
    )
    op.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS style_collections_fts USING fts5(
            collection_id UNINDEXED,
            name,
            category,
            summary,
            tags,
            user_notes,
            tokenize = 'unicode61 remove_diacritics 2'
        );
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS style_collections_fts;")
    op.execute("DROP TABLE IF EXISTS creative_techniques_fts;")
    op.drop_table("style_sources")
    op.drop_table("style_collection_techniques")
    op.drop_table("style_collections")
    op.drop_table("creative_techniques")
