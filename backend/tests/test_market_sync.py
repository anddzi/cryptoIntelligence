from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.asset import Asset
from app.models.market_ticker import MarketTicker
from app.services.market_sync_service import sync_markets
from tests.test_coingecko_adapter import MARKETS_FIXTURE


class FakeCoinGecko:
    def __init__(self, items: list[dict[str, Any]]):
        self._items = items
        self.calls: list[tuple[int, int]] = []

    async def fetch_markets(self, *, per_page: int, page: int) -> list[dict[str, Any]]:
        self.calls.append((per_page, page))
        return self._items if page == 1 else []


ETH_ITEM = {
    "id": "ethereum", "symbol": "eth", "name": "Ethereum",
    "current_price": 5000.0, "market_cap": 600000000000,
    "fully_diluted_valuation": None, "total_volume": 3000000000,
    "market_cap_rank": 2, "circulating_supply": 120000000,
    "total_supply": None, "max_supply": None,
    "image": None, "last_updated": "2026-07-04T10:00:00Z",
    "price_change_percentage_1h_in_currency": None,
    "price_change_percentage_24h_in_currency": -0.8,
    "price_change_percentage_7d_in_currency": 4.2,
}


async def test_sync_markets_creates_assets_and_tickers(session: AsyncSession) -> None:
    settings = Settings()
    adapter = FakeCoinGecko(MARKETS_FIXTURE + [ETH_ITEM])
    result = await sync_markets(session, adapter, settings)  # type: ignore[arg-type]
    assert result["assets_created"] == 2
    assert result["tickers_written"] == 2

    btc = (
        await session.execute(select(Asset).where(Asset.coingecko_id == "bitcoin"))
    ).scalar_one()
    assert btc.symbol == "BTC"
    assert float(btc.market_cap) == 2000000000000
    assert btc.market_cap_rank == 1

    ticker = (
        await session.execute(
            select(MarketTicker).where(MarketTicker.asset_id == btc.id)
        )
    ).scalar_one()
    assert float(ticker.price_usd) == 100000.0
    # ratio computed, never invented
    assert ticker.volume_market_cap_ratio is not None
    assert abs(float(ticker.volume_market_cap_ratio) - 0.025) < 1e-9

    # Missing FDV stays null (ETH fixture has fdv=None)
    eth = (
        await session.execute(select(Asset).where(Asset.coingecko_id == "ethereum"))
    ).scalar_one()
    eth_ticker = (
        await session.execute(
            select(MarketTicker).where(MarketTicker.asset_id == eth.id)
        )
    ).scalar_one()
    assert eth_ticker.fdv is None
    assert eth_ticker.volume_fdv_ratio is None


async def test_sync_markets_rerun_updates_not_duplicates(session: AsyncSession) -> None:
    settings = Settings()
    adapter = FakeCoinGecko(list(MARKETS_FIXTURE))
    await sync_markets(session, adapter, settings)  # type: ignore[arg-type]

    updated = dict(MARKETS_FIXTURE[0], current_price=105000.0)
    await sync_markets(session, FakeCoinGecko([updated]), settings)  # type: ignore[arg-type]

    assets = (await session.execute(select(Asset))).scalars().all()
    assert len(assets) == 1  # upsert, not duplicate
    tickers = (await session.execute(select(MarketTicker))).scalars().all()
    assert len(tickers) == 2  # append-only snapshots
