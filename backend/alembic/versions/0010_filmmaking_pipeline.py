"""M10 Antigravity AI Filmmaking Pipeline: VIDEO.md, Style Blueprints, Shot Planning, Reusable Bibles, Caption Engine & Render QA

Revision ID: 0010_filmmaking_pipeline
Revises: 0009_audio_singing_narration
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_filmmaking_pipeline"
down_revision = "0009_audio_singing_narration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Reference Intelligence: VIDEO.md & structured shot-by-shot breakdown on video_analyses
    with op.batch_alter_table("video_analyses") as batch_op:
        batch_op.add_column(sa.Column("video_md_content", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("shot_breakdown_json", sa.JSON(), nullable=True))

    # 2. Shot Director metadata on storyboard scenes
    with op.batch_alter_table("scenes") as batch_op:
        batch_op.add_column(sa.Column("shot_plan_json", sa.JSON(), nullable=True))

    # 3. Reusable Character Bible & Environment Library fields on project_bibles
    with op.batch_alter_table("project_bibles") as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_reusable_library",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch_op.add_column(sa.Column("spec_json", sa.JSON(), nullable=True))

    # 4. Dual Render Variant & Render QA Report on render_outputs
    with op.batch_alter_table("render_outputs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "caption_variant",
                sa.String(length=32),
                nullable=False,
                server_default="STANDARD",
            )
        )
        batch_op.add_column(sa.Column("qa_report_json", sa.JSON(), nullable=True))

    # 5. Creative Memory — Versioned Style Blueprints (STYLE_BLUEPRINT.md + structured JSON)
    op.create_table(
        "style_blueprints",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "collection_id",
            sa.String(length=36),
            sa.ForeignKey("style_collections.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "approval_status",
            sa.String(length=32),
            nullable=False,
            server_default="DRAFT",
            index=True,
        ),
        sa.Column("blueprint_json", sa.JSON(), nullable=False),
        sa.Column("markdown_content", sa.Text(), nullable=False, server_default=""),
        sa.Column("versions_history_json", sa.JSON(), nullable=False),
        sa.Column("source_reference_ids_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 6. Caption Engine — words.json + captions.ass + proofread workflow
    op.create_table(
        "caption_tracks",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("title", sa.String(length=255), nullable=False, server_default="Phụ đề động tiếng Việt"),
        sa.Column("preset", sa.String(length=48), nullable=False, server_default="TIKTOK_BOLD_POP"),
        sa.Column("grouping_mode", sa.String(length=32), nullable=False, server_default="GROUP_1_3_WORDS"),
        sa.Column("timing_source", sa.String(length=32), nullable=False, server_default="AUDIO_ANALYSIS_DRAFT"),
        sa.Column("words_json", sa.JSON(), nullable=False),
        sa.Column("ass_content", sa.Text(), nullable=False, server_default=""),
        sa.Column("highlighted_keywords_json", sa.JSON(), nullable=False),
        sa.Column("proofread_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column(
            "words_asset_id",
            sa.String(length=36),
            sa.ForeignKey("assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "ass_asset_id",
            sa.String(length=36),
            sa.ForeignKey("assets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("caption_tracks")
    op.drop_table("style_blueprints")
    with op.batch_alter_table("render_outputs") as batch_op:
        batch_op.drop_column("qa_report_json")
        batch_op.drop_column("caption_variant")
    with op.batch_alter_table("project_bibles") as batch_op:
        batch_op.drop_column("spec_json")
        batch_op.drop_column("is_reusable_library")
    with op.batch_alter_table("scenes") as batch_op:
        batch_op.drop_column("shot_plan_json")
    with op.batch_alter_table("video_analyses") as batch_op:
        batch_op.drop_column("shot_breakdown_json")
        batch_op.drop_column("video_md_content")
