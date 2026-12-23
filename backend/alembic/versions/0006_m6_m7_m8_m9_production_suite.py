"""Add M6 Video Takes, M7 Audio/Subtitles/Render Outputs, and M8 AI Film Studio tables.

Revision ID: 0006_m6_m7_m8_m9_production_suite
Revises: 0005_m5_storyboard_visual
Create Date: 2026-12-22 22:35:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_m6_m7_m8_m9_production_suite"
down_revision: Union[str, None] = "0005_m5_storyboard_visual"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "video_takes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("scene_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("take_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("provider_task_id", sa.String(length=255), nullable=True),
        sa.Column("prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("parameters_json", sa.JSON(), nullable=False),
        sa.Column("asset_id", sa.String(length=36), nullable=True),
        sa.Column("thumbnail_asset_id", sa.String(length=36), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="READY"),
        sa.Column("is_favorite", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scene_id"], ["scenes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["thumbnail_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_video_takes_project_id", "video_takes", ["project_id"])
    op.create_index("ix_video_takes_scene_id", "video_takes", ["scene_id"])
    op.create_index("ix_video_takes_status", "video_takes", ["status"])

    op.create_table(
        "audio_tracks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("scene_id", sa.String(length=36), nullable=True),
        sa.Column("track_type", sa.String(length=32), nullable=False, server_default="VOICEOVER"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("speaker_name", sa.String(length=120), nullable=True),
        sa.Column("voice_id", sa.String(length=120), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False, server_default="local_upload"),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("transcript_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("asset_id", sa.String(length=36), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("volume_db", sa.Float(), nullable=False, server_default="0"),
        sa.Column("start_offset_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ducking_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("rights_note", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="READY"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scene_id"], ["scenes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audio_tracks_project_id", "audio_tracks", ["project_id"])
    op.create_index("ix_audio_tracks_scene_id", "audio_tracks", ["scene_id"])
    op.create_index("ix_audio_tracks_track_type", "audio_tracks", ["track_type"])

    op.create_table(
        "subtitle_tracks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False, server_default="vi"),
        sa.Column("format", sa.String(length=16), nullable=False, server_default="SRT"),
        sa.Column("content_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("asset_id", sa.String(length=36), nullable=True),
        sa.Column("burn_in", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subtitle_tracks_project_id", "subtitle_tracks", ["project_id"])

    op.create_table(
        "render_outputs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("preset", sa.String(length=64), nullable=False, server_default="16:9_1080P"),
        sa.Column("aspect_ratio", sa.String(length=16), nullable=False, server_default="16:9"),
        sa.Column("target_width", sa.Integer(), nullable=False, server_default="1920"),
        sa.Column("target_height", sa.Integer(), nullable=False, server_default="1080"),
        sa.Column("fps", sa.Float(), nullable=False, server_default="30"),
        sa.Column("source_max_resolution", sa.String(length=64), nullable=True),
        sa.Column("upscaled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("burn_subtitles", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("audio_ducking", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("transition_type", sa.String(length=32), nullable=False, server_default="CUT"),
        sa.Column("asset_id", sa.String(length=36), nullable=True),
        sa.Column("thumbnail_asset_id", sa.String(length=36), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("video_codec", sa.String(length=64), nullable=True),
        sa.Column("audio_codec", sa.String(length=64), nullable=True),
        sa.Column("has_audio", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ffmpeg_log", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SUCCEEDED"),
        sa.Column("timeline_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["thumbnail_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_render_outputs_project_id", "render_outputs", ["project_id"])
    op.create_index("ix_render_outputs_status", "render_outputs", ["status"])

    op.create_table(
        "film_story_bibles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("genre", sa.String(length=64), nullable=False, server_default="SCI_FI"),
        sa.Column("logline", sa.Text(), nullable=False, server_default=""),
        sa.Column("premise", sa.Text(), nullable=False, server_default=""),
        sa.Column("theme", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("world_setting", sa.Text(), nullable=False, server_default=""),
        sa.Column("plot_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("acts_json", sa.JSON(), nullable=False),
        sa.Column("ending_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("aspect_ratio_style", sa.String(length=32), nullable=False, server_default="16:9"),
        sa.Column("director_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_film_story_bibles_project_id"),
    )
    op.create_index("ix_film_story_bibles_project_id", "film_story_bibles", ["project_id"])

    op.create_table(
        "continuity_issues",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("scene_id", sa.String(length=36), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False, server_default="CHARACTER"),
        sa.Column("severity", sa.String(length=16), nullable=False, server_default="WARNING"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("suggested_fix", sa.Text(), nullable=False, server_default=""),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scene_id"], ["scenes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_continuity_issues_project_id", "continuity_issues", ["project_id"])
    op.create_index("ix_continuity_issues_resolved", "continuity_issues", ["resolved"])


def downgrade() -> None:
    op.drop_table("continuity_issues")
    op.drop_table("film_story_bibles")
    op.drop_table("render_outputs")
    op.drop_table("subtitle_tracks")
    op.drop_table("audio_tracks")
    op.drop_table("video_takes")
