"""Add M10 Remotion Video Production Engine schema (motion_compositions + render_outputs engine columns).

Revision ID: 0008_m10_remotion_engine
Revises: 0007_google_flow_bridge
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008_m10_remotion_engine"
down_revision = "0007_google_flow_bridge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "motion_compositions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column(
            "production_mode",
            sa.String(length=32),
            nullable=False,
            server_default="MOTION_GRAPHICS",
        ),
        sa.Column("aspect_ratio", sa.String(length=16), nullable=False, server_default="9:16"),
        sa.Column("width", sa.Integer(), nullable=False, server_default="1080"),
        sa.Column("height", sa.Integer(), nullable=False, server_default="1920"),
        sa.Column("fps", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("composition_json", sa.JSON(), nullable=False),
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="DRAFT"),
        sa.Column("version_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id"),
    )
    op.create_index(
        "ix_motion_compositions_project_id", "motion_compositions", ["project_id"], unique=True
    )

    with op.batch_alter_table("render_outputs") as batch_op:
        batch_op.add_column(
            sa.Column(
                "render_engine",
                sa.String(length=32),
                nullable=False,
                server_default="FFMPEG",
            )
        )
        batch_op.add_column(
            sa.Column(
                "production_mode",
                sa.String(length=32),
                nullable=False,
                server_default="CINEMATIC_AI",
            )
        )
        batch_op.create_index("ix_render_outputs_render_engine", ["render_engine"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("render_outputs") as batch_op:
        batch_op.drop_index("ix_render_outputs_render_engine")
        batch_op.drop_column("production_mode")
        batch_op.drop_column("render_engine")

    op.drop_index("ix_motion_compositions_project_id", table_name="motion_compositions")
    op.drop_table("motion_compositions")
