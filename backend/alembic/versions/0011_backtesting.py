"""Phase 12: signal_history, backtest_runs. Additive.

Revision ID: 0011
Revises: 0010
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "signal_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("signal_type", sa.String(48), nullable=False),
        sa.Column("signal_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entry_price", sa.Numeric()),
        sa.Column(
            "features", postgresql.JSONB(), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("future_return_4h", sa.Numeric()),
        sa.Column("future_return_24h", sa.Numeric()),
        sa.Column("future_return_7d", sa.Numeric()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_signal_history_asset", "signal_history", ["asset_id"])
    op.create_index("ix_signal_history_type_time", "signal_history", ["signal_type", "signal_time"])

    op.create_table(
        "backtest_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("strategy", postgresql.JSONB(), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True)),
        sa.Column("period_end", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), nullable=False, server_default="completed"),
        sa.Column(
            "metrics", postgresql.JSONB(), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
    )


def downgrade() -> None:
    op.drop_table("backtest_runs")
    op.drop_index("ix_signal_history_type_time", table_name="signal_history")
    op.drop_index("ix_signal_history_asset", table_name="signal_history")
    op.drop_table("signal_history")
