"""Add M5 Storyboard, Scenes, Project Bibles, and Visual Candidates tables.

Revision ID: 0005_m5_storyboard_visual
Revises: 0004_m4_style_applications
Create Date: 2026-12-22 22:15:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_m5_storyboard_visual"
down_revision: Union[str, None] = "0004_m4_style_applications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "storyboards",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("current_version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_storyboards_project_id"),
    )
    op.create_index("ix_storyboards_project_id", "storyboards", ["project_id"])
    op.create_index("ix_storyboards_approval_status", "storyboards", ["approval_status"])

    op.create_table(
        "storyboard_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("storyboard_id", sa.String(length=36), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("change_summary", sa.String(length=255), nullable=True),
        sa.Column("scenes_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("generation_metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["storyboard_id"], ["storyboards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storyboard_id", "version_no", name="uq_storyboard_version_no"),
    )
    op.create_index("ix_storyboard_versions_storyboard_id", "storyboard_versions", ["storyboard_id"])

    op.create_table(
        "scenes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("storyboard_id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("scene_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("duration_sec", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("narration_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("visual_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("shot_type", sa.String(length=120), nullable=False, server_default="Trung cảnh"),
        sa.Column("camera_angle", sa.String(length=120), nullable=False, server_default="Ngang tầm mắt"),
        sa.Column("camera_movement", sa.String(length=120), nullable=False, server_default="Tĩnh"),
        sa.Column("subject_movement", sa.Text(), nullable=False, server_default=""),
        sa.Column("lighting", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("composition", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("mood", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("image_prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("video_prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("selected_image_asset_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["storyboard_id"], ["storyboards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["selected_image_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_scenes_storyboard_id", "scenes", ["storyboard_id"])
    op.create_index("ix_scenes_project_id", "scenes", ["project_id"])
    op.create_index("ix_scenes_scene_order", "scenes", ["scene_order"])
    op.create_index("ix_scenes_approval_status", "scenes", ["approval_status"])

    op.create_table(
        "project_bibles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("bible_type", sa.String(length=32), nullable=False, server_default="CHARACTER"),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("attributes_json", sa.JSON(), nullable=False),
        sa.Column("reference_asset_id", sa.String(length=36), nullable=True),
        sa.Column("locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reference_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_project_bibles_project_id", "project_bibles", ["project_id"])
    op.create_index("ix_project_bibles_bible_type", "project_bibles", ["bible_type"])

    op.create_table(
        "visual_candidates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("scene_id", sa.String(length=36), nullable=True),
        sa.Column("bible_id", sa.String(length=36), nullable=True),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("asset_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("parameters_json", sa.JSON(), nullable=False),
        sa.Column("reference_asset_ids_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="CANDIDATE"),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scene_id"], ["scenes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["bible_id"], ["project_bibles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_visual_candidates_project_id", "visual_candidates", ["project_id"])
    op.create_index("ix_visual_candidates_scene_id", "visual_candidates", ["scene_id"])
    op.create_index("ix_visual_candidates_bible_id", "visual_candidates", ["bible_id"])
    op.create_index("ix_visual_candidates_job_id", "visual_candidates", ["job_id"])
    op.create_index("ix_visual_candidates_status", "visual_candidates", ["status"])
    op.create_index("ix_visual_candidates_created_at", "visual_candidates", ["created_at"])


def downgrade() -> None:
    op.drop_table("visual_candidates")
    op.drop_table("project_bibles")
    op.drop_table("scenes")
    op.drop_table("storyboard_versions")
    op.drop_table("storyboards")
