"""Phase 10: macro_events, market_regime_snapshots, social_posts. Additive.

Revision ID: 0009
Revises: 0008
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

_JSONB_OBJ = sa.text("'{}'::jsonb")
_JSONB_LIST = sa.text("'[]'::jsonb")


def upgrade() -> None:
    op.create_table(
        "macro_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_name", sa.Text(), nullable=False),
        sa.Column("country", sa.String(8)),
        sa.Column("event_type", sa.String(32)),
        sa.Column("scheduled_time", sa.DateTime(timezone=True)),
        sa.Column("actual_time", sa.DateTime(timezone=True)),
        sa.Column("previous_value", sa.Numeric()),
        sa.Column("forecast_value", sa.Numeric()),
        sa.Column("actual_value", sa.Numeric()),
        sa.Column("surprise_value", sa.Numeric()),
        sa.Column("importance", sa.Integer()),
        sa.Column("sentiment", sa.String(16)),
        sa.Column("expected_impact", sa.Text()),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=_JSONB_OBJ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_macro_events_scheduled", "macro_events", ["scheduled_time"])

    op.create_table(
        "market_regime_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, unique=True),
        sa.Column("regime", sa.String(24), nullable=False),
        sa.Column("confidence_score", sa.Integer()),
        sa.Column("crypto_trend_score", sa.Integer()),
        sa.Column("breadth_score", sa.Integer()),
        sa.Column("volatility_score", sa.Integer()),
        sa.Column("macro_risk_score", sa.Integer()),
        sa.Column("explanation", postgresql.JSONB(), nullable=False, server_default=_JSONB_LIST),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=_JSONB_OBJ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "social_posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="x"),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("account_handle", sa.String(64)),
        sa.Column("account_name", sa.String(128)),
        sa.Column("account_group", sa.String(32)),
        sa.Column("account_authority_score", sa.Integer()),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("url", sa.Text()),
        sa.Column("posted_at", sa.DateTime(timezone=True)),
        sa.Column(
            "fetched_at", sa.DateTime(timezone=True), nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("post_class", sa.String(32)),
        sa.Column("is_rumor", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("virality_score", sa.Integer()),
        sa.Column("metrics", postgresql.JSONB(), nullable=False, server_default=_JSONB_OBJ),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=_JSONB_OBJ),
        sa.UniqueConstraint("provider", "external_id"),
    )
    op.create_index("ix_social_posts_posted", "social_posts", ["posted_at"])
    op.create_index("ix_social_posts_handle", "social_posts", ["account_handle"])


def downgrade() -> None:
    op.drop_index("ix_social_posts_handle", table_name="social_posts")
    op.drop_index("ix_social_posts_posted", table_name="social_posts")
    op.drop_table("social_posts")
    op.drop_table("market_regime_snapshots")
    op.drop_index("ix_macro_events_scheduled", table_name="macro_events")
    op.drop_table("macro_events")
