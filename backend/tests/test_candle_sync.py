from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.ccxt_public import CCXTPublicAdapter
from app.models.asset import Asset, AssetProviderMapping
from app.models.candle import Candle
from app.services.market_sync_service import sync_candles
from tests.test_ccxt_adapter import FakeExchange, make_factory

OHLCV = [
    [1720000000000, 100.0, 110.0, 95.0, 105.0, 1000.0],
    [1720003600000, 105.0, 112.0, 101.0, 108.0, 1200.0],
]


async def _seed_asset(session: AsyncSession, symbol: str, rank: int) -> Asset:
    asset = Asset(coingecko_id=symbol.lower(), symbol=symbol, name=symbol, market_cap_rank=rank)
    session.add(asset)
    await session.commit()
    return asset


async def test_sync_candles_resolves_and_stores(session: AsyncSession) -> None:
    settings = Settings()
    sol = await _seed_asset(session, "SOL", 5)
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({"SOL/USDT": {"active": True}}, ohlcv=OHLCV),
            "coinbase": FakeExchange({}),
            "kraken": FakeExchange({}),
        })
    )
    result = await sync_candles(session, adapter, settings, max_assets=1)
    # tier-1 asset (rank 5 < TOP_N_TIER1) -> 4 timeframes x 2 rows
    assert result["candles_written"] == 8

    mapping = (
        await session.execute(
            select(AssetProviderMapping).where(AssetProviderMapping.asset_id == sol.id)
        )
    ).scalar_one()
    assert mapping.exchange == "binance"
    assert mapping.provider_symbol == "SOL/USDT"

    candles = (
        await session.execute(select(Candle).where(Candle.timeframe == "1h"))
    ).scalars().all()
    assert len(candles) == 2
    assert candles[0].exchange == "binance"
    assert candles[0].pair == "SOL/USDT"
    assert candles[0].source == "ccxt"


async def test_sync_candles_rerun_upserts(session: AsyncSession) -> None:
    settings = Settings()
    await _seed_asset(session, "SOL", 5)
    factory = make_factory({
        "binance": FakeExchange({"SOL/USDT": {"active": True}}, ohlcv=OHLCV),
        "coinbase": FakeExchange({}),
        "kraken": FakeExchange({}),
    })
    await sync_candles(session, CCXTPublicAdapter(exchange_factory=factory), settings, max_assets=1)
    await sync_candles(session, CCXTPublicAdapter(exchange_factory=factory), settings, max_assets=1)
    total = len((await session.execute(select(Candle))).scalars().all())
    assert total == 8  # no duplicates after rerun


async def test_sync_candles_skips_unlisted_asset(session: AsyncSession) -> None:
    settings = Settings()
    await _seed_asset(session, "OBSCURE", 400)
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({}),
            "coinbase": FakeExchange({}),
            "kraken": FakeExchange({}),
        })
    )
    result = await sync_candles(session, adapter, settings, max_assets=1)
    assert result["assets_skipped_no_canonical"] == 1
    assert result["candles_written"] == 0
    # negative resolution is cached so the next run does not re-query venues
    mapping = (
        await session.execute(select(AssetProviderMapping))
    ).scalar_one()
    assert mapping.exchange is None
