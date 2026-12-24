"""Add Audio System Update (Singing & Narration): projects.audio_mode, song_projects, and audio_tracks DSP columns.

Revision ID: 0009_audio_singing_narration
Revises: 0008_m10_remotion_engine
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_audio_singing_narration"
down_revision = "0008_m10_remotion_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("projects") as batch_op:
        batch_op.add_column(
            sa.Column(
                "audio_mode",
                sa.String(length=32),
                nullable=False,
                server_default="NARRATION",
            )
        )
        batch_op.create_index("ix_projects_audio_mode", ["audio_mode"], unique=False)

    with op.batch_alter_table("audio_tracks") as batch_op:
        batch_op.add_column(
            sa.Column(
                "audio_role",
                sa.String(length=32),
                nullable=False,
                server_default="VOICEOVER",
            )
        )
        batch_op.add_column(sa.Column("bpm", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("waveform_json", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("beat_markers_json", sa.JSON(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "approval_status",
                sa.String(length=32),
                nullable=False,
                server_default="DRAFT",
            )
        )

    op.create_table(
        "song_projects",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("genre", sa.String(length=80), nullable=False, server_default="V-Pop / Modern Pop"),
        sa.Column("mood", sa.String(length=120), nullable=False, server_default="Truyền cảm hứng, hiện đại"),
        sa.Column("vocal_style", sa.String(length=120), nullable=False, server_default="Giọng nữ trong trẻo, giàu cảm xúc"),
        sa.Column("tempo_bpm", sa.Integer(), nullable=False, server_default="108"),
        sa.Column("musical_key", sa.String(length=32), nullable=False, server_default="C Major"),
        sa.Column("language", sa.String(length=32), nullable=False, server_default="vi"),
        sa.Column("target_duration_sec", sa.Integer(), nullable=False, server_default="45"),
        sa.Column("instrumental_only", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("lyrics_sections_json", sa.JSON(), nullable=False),
        sa.Column("full_lyrics_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("music_prompt", sa.Text(), nullable=False, server_default=""),
        sa.Column("lyrics_approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("music_approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("versions_history_json", sa.JSON(), nullable=False),
        sa.Column("originality_check_json", sa.JSON(), nullable=False),
        sa.Column("selected_song_track_id", sa.String(length=36), nullable=True),
        sa.Column("timeline_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["selected_song_track_id"], ["audio_tracks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id"),
    )
    op.create_index("ix_song_projects_project_id", "song_projects", ["project_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_song_projects_project_id", table_name="song_projects")
    op.drop_table("song_projects")

    with op.batch_alter_table("audio_tracks") as batch_op:
        batch_op.drop_column("approval_status")
        batch_op.drop_column("beat_markers_json")
        batch_op.drop_column("waveform_json")
        batch_op.drop_column("bpm")
        batch_op.drop_column("audio_role")

    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_index("ix_projects_audio_mode")
        batch_op.drop_column("audio_mode")
