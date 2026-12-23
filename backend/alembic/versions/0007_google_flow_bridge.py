"""Add Google Flow Bridge columns: billing_source, approval_locked, reference_asset_ids_json.

Revision ID: 0007_google_flow_bridge
Revises: 0006_m6_m7_m8_m9_production_suite
Create Date: 2026-12-22 23:25:00+00:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_google_flow_bridge"
down_revision: Union[str, None] = "0006_m6_m7_m8_m9_production_suite"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "video_takes",
        sa.Column(
            "billing_source",
            sa.String(length=32),
            nullable=False,
            server_default="SUBSCRIPTION_CREDITS",
        ),
    )
    op.add_column(
        "video_takes",
        sa.Column(
            "approval_locked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "video_takes",
        sa.Column(
            "reference_asset_ids_json",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
    )
    op.add_column(
        "usage_ledger",
        sa.Column(
            "billing_source",
            sa.String(length=32),
            nullable=False,
            server_default="API_BILLING",
        ),
    )


def downgrade() -> None:
    op.drop_column("usage_ledger", "billing_source")
    op.drop_column("video_takes", "reference_asset_ids_json")
    op.drop_column("video_takes", "approval_locked")
    op.drop_column("video_takes", "billing_source")
