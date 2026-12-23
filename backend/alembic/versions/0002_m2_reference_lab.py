"""Add M2 Video Reference Lab tables (assets, reference_videos, transcripts, keyframes, analyses, insights).

Revision ID: 0002_m2_reference_lab
Revises: 0001_initial_m0_m1
Create Date: 2026-12-22 13:25:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_m2_reference_lab"
down_revision: Union[str, None] = "0001_initial_m0_m1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("media_type", sa.String(length=32), nullable=False),
        sa.Column("relative_path", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_assets_media_type", "assets", ["media_type"])
    op.create_index("ix_assets_sha256", "assets", ["sha256"])

    op.create_table(
        "reference_videos",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("creator_name", sa.String(length=255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("embed_html", sa.Text(), nullable=True),
        sa.Column("thumbnail_url", sa.Text(), nullable=True),
        sa.Column("local_media_asset_id", sa.String(length=36), nullable=True),
        sa.Column("thumbnail_asset_id", sa.String(length=36), nullable=True),
        sa.Column("audio_asset_id", sa.String(length=36), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Float(), nullable=True),
        sa.Column("video_codec", sa.String(length=64), nullable=True),
        sa.Column("audio_codec", sa.String(length=64), nullable=True),
        sa.Column("has_audio", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("rights_note", sa.Text(), nullable=True),
        sa.Column("ingest_status", sa.String(length=32), nullable=False),
        sa.Column("analysis_modules_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["local_media_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["thumbnail_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["audio_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reference_videos_platform", "reference_videos", ["platform"])
    op.create_index("ix_reference_videos_ingest_status", "reference_videos", ["ingest_status"])
    op.create_index("ix_reference_videos_created_at", "reference_videos", ["created_at"])

    op.create_table(
        "video_transcripts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("reference_video_id", sa.String(length=36), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("full_text", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["reference_video_id"], ["reference_videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reference_video_id"),
    )
    op.create_index("ix_video_transcripts_reference_video_id", "video_transcripts", ["reference_video_id"])

    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("transcript_id", sa.String(length=36), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("speaker", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(["transcript_id"], ["video_transcripts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transcript_segments_transcript_id", "transcript_segments", ["transcript_id"])

    op.create_table(
        "keyframes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("reference_video_id", sa.String(length=36), nullable=False),
        sa.Column("timestamp_ms", sa.Integer(), nullable=False),
        sa.Column("scene_score", sa.Float(), nullable=True),
        sa.Column("asset_id", sa.String(length=36), nullable=False),
        sa.Column("image_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["reference_video_id"], ["reference_videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_keyframes_reference_video_id", "keyframes", ["reference_video_id"])
    op.create_index("ix_keyframes_timestamp_ms", "keyframes", ["timestamp_ms"])

    op.create_table(
        "video_analyses",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("reference_video_id", sa.String(length=36), nullable=False),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("analysis_version", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("enabled_modules_json", sa.JSON(), nullable=False),
        sa.Column("report_json", sa.JSON(), nullable=False),
        sa.Column("overall_confidence_label", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["reference_video_id"], ["reference_videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_video_analyses_reference_video_id", "video_analyses", ["reference_video_id"])
    op.create_index("ix_video_analyses_created_at", "video_analyses", ["created_at"])

    op.create_table(
        "video_analysis_segments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), nullable=False),
        sa.Column("segment_index", sa.Integer(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("segment_role", sa.String(length=64), nullable=False),
        sa.Column("transcript_excerpt", sa.Text(), nullable=False),
        sa.Column("visual_summary", sa.Text(), nullable=False),
        sa.Column("camera_angle", sa.String(length=120), nullable=False),
        sa.Column("camera_movement", sa.String(length=120), nullable=False),
        sa.Column("editing_technique", sa.String(length=160), nullable=False),
        sa.Column("audio_notes", sa.Text(), nullable=False),
        sa.Column("creative_lesson", sa.Text(), nullable=False),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("keyframe_id", sa.String(length=36), nullable=True),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["video_analyses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["keyframe_id"], ["keyframes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_video_analysis_segments_analysis_id", "video_analysis_segments", ["analysis_id"])

    op.create_table(
        "creative_insights",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("analysis_id", sa.String(length=36), nullable=False),
        sa.Column("reference_video_id", sa.String(length=36), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("finding", sa.Text(), nullable=False),
        sa.Column("lesson", sa.Text(), nullable=False),
        sa.Column("insight_type", sa.String(length=32), nullable=False),
        sa.Column("confidence_note", sa.Text(), nullable=True),
        sa.Column("start_ms", sa.Integer(), nullable=True),
        sa.Column("end_ms", sa.Integer(), nullable=True),
        sa.Column("keyframe_id", sa.String(length=36), nullable=True),
        sa.Column("prompt_fragment", sa.Text(), nullable=True),
        sa.Column("selected_for_kb", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["video_analyses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reference_video_id"], ["reference_videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["keyframe_id"], ["keyframes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_creative_insights_analysis_id", "creative_insights", ["analysis_id"])
    op.create_index("ix_creative_insights_reference_video_id", "creative_insights", ["reference_video_id"])
    op.create_index("ix_creative_insights_category", "creative_insights", ["category"])


def downgrade() -> None:
    op.drop_table("creative_insights")
    op.drop_table("video_analysis_segments")
    op.drop_table("video_analyses")
    op.drop_table("keyframes")
    op.drop_table("transcript_segments")
    op.drop_table("video_transcripts")
    op.drop_table("reference_videos")
    op.drop_table("assets")
