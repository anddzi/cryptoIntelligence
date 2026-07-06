"""Phase 11: quant_metrics + quant/macro/social columns on asset_scores.
Additive only.

Revision ID: 0010
Revises: 0009
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quant_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timeframe", sa.String(8), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("momentum_score", sa.Integer()),
        sa.Column("market_rank", sa.Integer()),
        sa.Column("relative_strength_btc", sa.Numeric()),
        sa.Column("relative_strength_eth", sa.Numeric()),
        sa.Column("correlation_btc", sa.Numeric()),
        sa.Column("beta_btc", sa.Numeric()),
        sa.Column("overextension_score", sa.Integer()),
        sa.Column("anomaly_score", sa.Integer()),
        sa.Column("anomaly_type", sa.String(48)),
        sa.Column("quant_score", sa.Integer()),
        sa.Column(
            "explanation", postgresql.JSONB(), nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "metadata", postgresql.JSONB(), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("asset_id", "timeframe", "timestamp"),
    )
    op.create_index("ix_quant_metrics_asset", "quant_metrics", ["asset_id", "timestamp"])

    op.add_column("asset_scores", sa.Column("quant_score", sa.Integer()))
    op.add_column("asset_scores", sa.Column("macro_score", sa.Integer()))
    op.add_column("asset_scores", sa.Column("social_score", sa.Integer()))


def downgrade() -> None:
    op.drop_column("asset_scores", "social_score")
    op.drop_column("asset_scores", "macro_score")
    op.drop_column("asset_scores", "quant_score")
    op.drop_index("ix_quant_metrics_asset", table_name="quant_metrics")
    op.drop_table("quant_metrics")
