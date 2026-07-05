"""Phase 2: assets, asset_provider_mappings, market_tickers,
candles (hypertable), watchlist_items.

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-04
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("coingecko_id", sa.String(128), unique=True),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("category", sa.String(128)),
        sa.Column("asset_type", sa.String(32), nullable=False, server_default="crypto"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("market_cap", sa.Numeric(30, 2)),
        sa.Column("fdv", sa.Numeric(30, 2)),
        sa.Column("circulating_supply", sa.Numeric(38, 8)),
        sa.Column("total_supply", sa.Numeric(38, 8)),
        sa.Column("max_supply", sa.Numeric(38, 8)),
        sa.Column("market_cap_rank", sa.Integer()),
        sa.Column("homepage_url", sa.Text()),
        sa.Column("image_url", sa.Text()),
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_assets_symbol", "assets", ["symbol"])
    op.create_index("ix_assets_market_cap", "assets", ["market_cap"])

    op.create_table(
        "asset_provider_mappings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("provider_asset_id", sa.String(128), nullable=False),
        sa.Column("provider_symbol", sa.String(64)),
        sa.Column("exchange", sa.String(64)),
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
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("provider", "provider_asset_id", "exchange"),
    )
    op.create_index("ix_apm_asset", "asset_provider_mappings", ["asset_id"])

    op.create_table(
        "market_tickers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("price_usd", sa.Numeric(30, 12)),
        sa.Column("market_cap", sa.Numeric(30, 2)),
        sa.Column("fdv", sa.Numeric(30, 2)),
        sa.Column("volume_24h", sa.Numeric(30, 2)),
        sa.Column("price_change_1h", sa.Numeric(12, 4)),
        sa.Column("price_change_24h", sa.Numeric(12, 4)),
        sa.Column("price_change_7d", sa.Numeric(12, 4)),
        sa.Column("volume_market_cap_ratio", sa.Numeric(14, 6)),
        sa.Column("volume_fdv_ratio", sa.Numeric(14, 6)),
        sa.Column("volume_7d_avg", sa.Numeric(30, 2)),
        sa.Column("volume_30d_avg", sa.Numeric(30, 2)),
        sa.Column("exchange_count", sa.Integer()),
        sa.Column("single_exchange_volume_share", sa.Numeric(6, 4)),
        sa.Column(
            "volume_data_stale", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("source_timestamp", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "ix_market_tickers_asset_created", "market_tickers", ["asset_id", "created_at"]
    )

    # Candles: composite PK includes the partition column (hypertable rule).
    op.create_table(
        "candles",
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("exchange", sa.String(64), nullable=False),
        sa.Column("timeframe", sa.String(8), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open", sa.Numeric(30, 12), nullable=False),
        sa.Column("high", sa.Numeric(30, 12), nullable=False),
        sa.Column("low", sa.Numeric(30, 12), nullable=False),
        sa.Column("close", sa.Numeric(30, 12), nullable=False),
        sa.Column("volume", sa.Numeric(30, 8)),
        sa.Column("pair", sa.String(32)),
        sa.Column("source", sa.String(64), nullable=False, server_default="ccxt"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("asset_id", "exchange", "timeframe", "timestamp"),
    )
    op.create_index(
        "ix_candles_asset_tf_time", "candles", ["asset_id", "timeframe", "timestamp"]
    )
    op.execute(
        "SELECT create_hypertable('candles', 'timestamp', "
        "if_not_exists => TRUE, migrate_data => TRUE)"
    )

    op.create_table(
        "watchlist_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("note", sa.String(512)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("asset_id"),
    )

    # CoinGecko works keyless on the free tier — the key is optional, so
    # the correct initial status is not_configured, not missing_key.
    op.execute(
        "UPDATE integrations SET status = 'not_configured' "
        "WHERE provider = 'coingecko' AND status = 'missing_key'"
    )


def downgrade() -> None:
    op.drop_table("watchlist_items")
    op.drop_index("ix_candles_asset_tf_time", table_name="candles")
    op.drop_table("candles")
    op.drop_index("ix_market_tickers_asset_created", table_name="market_tickers")
    op.drop_table("market_tickers")
    op.drop_index("ix_apm_asset", table_name="asset_provider_mappings")
    op.drop_table("asset_provider_mappings")
    op.drop_index("ix_assets_market_cap", table_name="assets")
    op.drop_index("ix_assets_symbol", table_name="assets")
    op.drop_table("assets")
