"""Phase 7: asset_scores.

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-05
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_JSONB_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "asset_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("technical_score", sa.Integer()),
        sa.Column("fundamental_score", sa.Integer()),
        sa.Column("news_score", sa.Integer()),
        sa.Column("liquidity_score", sa.Integer()),
        sa.Column("risk_score", sa.Integer()),
        sa.Column("confidence_score", sa.Integer()),
        sa.Column("overall_score", sa.Integer()),
        sa.Column("status", sa.String(32)),
        sa.Column("main_reason", sa.Text()),
        sa.Column(
            "components_included",
            postgresql.JSONB(),
            nullable=False,
            server_default=_JSONB_LIST,
        ),
        sa.Column(
            "required_confirmation",
            postgresql.JSONB(),
            nullable=False,
            server_default=_JSONB_LIST,
        ),
        sa.Column("risk_flags", postgresql.JSONB(), nullable=False, server_default=_JSONB_LIST),
        sa.Column(
            "explanation",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("asset_id", "timestamp"),
    )
    op.create_index("ix_asset_scores_asset_time", "asset_scores", ["asset_id", "timestamp"])
    op.create_index("ix_asset_scores_overall", "asset_scores", ["overall_score"])


def downgrade() -> None:
    op.drop_index("ix_asset_scores_overall", table_name="asset_scores")
    op.drop_index("ix_asset_scores_asset_time", table_name="asset_scores")
    op.drop_table("asset_scores")
