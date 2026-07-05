"""Phase 4: technical_indicators, technical_scores.

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-05
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "technical_indicators",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exchange", sa.String(64)),
        sa.Column("timeframe", sa.String(8), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ema_20", sa.Numeric(30, 12)),
        sa.Column("ema_50", sa.Numeric(30, 12)),
        sa.Column("ema_200", sa.Numeric(30, 12)),
        sa.Column("sma_20", sa.Numeric(30, 12)),
        sa.Column("sma_50", sa.Numeric(30, 12)),
        sa.Column("rsi_14", sa.Numeric(8, 4)),
        sa.Column("macd", sa.Numeric(30, 12)),
        sa.Column("macd_signal", sa.Numeric(30, 12)),
        sa.Column("macd_histogram", sa.Numeric(30, 12)),
        sa.Column("atr_14", sa.Numeric(30, 12)),
        sa.Column("bollinger_upper", sa.Numeric(30, 12)),
        sa.Column("bollinger_middle", sa.Numeric(30, 12)),
        sa.Column("bollinger_lower", sa.Numeric(30, 12)),
        sa.Column("volume_ma_20", sa.Numeric(30, 8)),
        sa.Column("volume_spike_ratio", sa.Numeric(12, 4)),
        sa.Column(
            "metadata",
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
        sa.UniqueConstraint("asset_id", "timeframe", "timestamp"),
    )
    op.create_index(
        "ix_tech_ind_asset_tf_time",
        "technical_indicators",
        ["asset_id", "timeframe", "timestamp"],
    )

    op.create_table(
        "technical_scores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timeframe", sa.String(8), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("technical_score", sa.Integer(), nullable=False),
        sa.Column("trend_state", sa.String(16), nullable=False),
        sa.Column("momentum_state", sa.String(16), nullable=False),
        sa.Column("volatility_state", sa.String(16), nullable=False),
        sa.Column("volume_state", sa.String(24), nullable=False),
        sa.Column(
            "risk_flags",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "support_levels",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "resistance_levels",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "explanation",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "penalties",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("asset_id", "timeframe", "timestamp"),
        sa.CheckConstraint(
            "technical_score >= 0 AND technical_score <= 100",
            name="ck_technical_scores_score_range",
        ),
    )
    op.create_index(
        "ix_tech_score_asset_tf_time",
        "technical_scores",
        ["asset_id", "timeframe", "timestamp"],
    )


def downgrade() -> None:
    op.drop_index("ix_tech_score_asset_tf_time", table_name="technical_scores")
    op.drop_table("technical_scores")
    op.drop_index("ix_tech_ind_asset_tf_time", table_name="technical_indicators")
    op.drop_table("technical_indicators")
