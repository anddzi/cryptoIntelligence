"""Phase 9.5: assets.asset_class + deterministic backfill.

Additive only — existing rows keep all data; server_default guarantees old
rows are valid immediately. No data reset required.

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

_STABLE = (
    "USDT", "USDC", "DAI", "TUSD", "USDE", "FDUSD", "PYUSD", "USDD", "GUSD",
    "USDP", "FRAX", "LUSD", "USDS", "BUSD", "EURC", "EURT", "USD1", "USDY",
    "USDX", "CRVUSD", "GHO", "MIM", "SUSD", "USDB", "AEUR", "XAUT", "PAXG",
)
_LST = (
    "STETH", "WSTETH", "RETH", "CBETH", "METH", "WEETH", "EETH", "EZETH",
    "RSETH", "JITOSOL", "MSOL", "BNSOL", "SFRXETH", "FRXETH", "LSETH",
    "OSETH", "SWETH", "STSOL", "ANKRETH", "WBETH", "STMATIC", "SAVAX",
)
_WRAPPED = (
    "WBTC", "WETH", "WBNB", "WMATIC", "WPOL", "WAVAX", "WTRX", "WFTM",
    "CBBTC", "TBTC", "BTCB", "RENBTC", "HBTC", "WSOL", "WKAVA",
)
_EXCHANGE = ("BNB", "OKB", "CRO", "LEO", "KCS", "GT", "BGB", "MX", "HT", "FTT", "WOO")
_MEME = (
    "DOGE", "SHIB", "PEPE", "WIF", "BONK", "FLOKI", "MEME", "BRETT",
    "POPCAT", "MOG", "PNUT", "FARTCOIN", "TURBO", "NEIRO", "SPX", "BOME",
    "MEW", "GIGA", "PONKE", "TRUMP", "MELANIA", "DOGS", "CAT", "AI16Z",
)


def _bulk(cls: str, symbols: tuple[str, ...]) -> None:
    placeholders = ", ".join(f"'{s}'" for s in symbols)
    op.execute(
        f"UPDATE assets SET asset_class = '{cls}' "
        f"WHERE upper(symbol) IN ({placeholders}) AND asset_class = 'unknown'"
    )


def upgrade() -> None:
    op.add_column(
        "assets",
        sa.Column(
            "asset_class", sa.String(32), nullable=False, server_default="unknown"
        ),
    )
    op.create_index("ix_assets_asset_class", "assets", ["asset_class"])

    _bulk("stablecoin", _STABLE)
    _bulk("liquid_staking", _LST)
    _bulk("wrapped", _WRAPPED)
    _bulk("exchange_token", _EXCHANGE)
    _bulk("memecoin", _MEME)
    op.execute(
        "UPDATE assets SET asset_class = 'crypto' WHERE asset_class = 'unknown'"
    )
    # The next sync_markets run re-classifies everything via the shared
    # classifier, so list drift self-heals without further migrations.


def downgrade() -> None:
    op.drop_index("ix_assets_asset_class", table_name="assets")
    op.drop_column("assets", "asset_class")
