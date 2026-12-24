"""M10.2 Professional Animation & Storytelling Upgrade: Verbatim Transcript & Transcript Approval on CaptionTrack

Revision ID: 0011_m10_2_captions_review
Revises: 0010_filmmaking_pipeline
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_m10_2_captions_review"
down_revision = "0010_filmmaking_pipeline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("caption_tracks") as batch_op:
        batch_op.add_column(sa.Column("original_transcript", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "transcript_approved",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("caption_tracks") as batch_op:
        batch_op.drop_column("transcript_approved")
        batch_op.drop_column("original_transcript")
