"""Write-side sync logic: CoinGecko markets -> assets + tickers;
CCXT -> canonical pair resolution + candles.

Pure async functions taking (session, adapter, ...) so tests inject fakes.
Every provider call is recorded through usage_service (cost-tracking rule).
Missing data is stored as null — never invented.
"""

from __future__ import annotations

import logging
import math
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.base import IntegrationStatus
from app.integrations.ccxt_public import CCXTPublicAdapter
from app.integrations.coingecko import CoinGeckoAdapter
from app.models.asset import Asset, AssetProviderMapping
from app.models.integration import Integration
from app.models.market_ticker import MarketTicker
from app.models.watchlist_item import WatchlistItem
from app.services.asset_classifier import classify, skipped_for_candles
from app.services.usage_service import record_usage

logger = logging.getLogger(__name__)

_UNIVERSE_SIZES = {"top_100": 100, "top_300": 300, "top_500": 500}
_PAGE_SIZE = 250


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def _mark_provider_synced(session: AsyncSession, provider: str) -> None:
    row = (
        await session.execute(select(Integration).where(Integration.provider == provider))
    ).scalar_one_or_none()
    if row is not None:
        row.last_successful_sync = datetime.now(UTC)
        row.status = IntegrationStatus.CONNECTED.value
        row.last_error = None


async def sync_markets(
    session: AsyncSession,
    adapter: CoinGeckoAdapter,
    settings: Settings,
) -> dict[str, int]:
    """Upsert assets and append ticker snapshots from /coins/markets."""
    universe = _UNIVERSE_SIZES.get(settings.universe.default_asset_universe, 500)
    pages = math.ceil(universe / _PAGE_SIZE)

    items: list[dict[str, Any]] = []
    for page in range(1, pages + 1):
        per_page = min(_PAGE_SIZE, universe - len(items))
        items.extend(await adapter.fetch_markets(per_page=per_page, page=page))
    await record_usage(session, "coingecko", requests=pages)

    existing = {
        asset.coingecko_id: asset
        for asset in (
            await session.execute(select(Asset).where(Asset.coingecko_id.is_not(None)))
        ).scalars()
    }

    assets_created = 0
    tickers_written = 0
    now = datetime.now(UTC)

    for item in items:
        cg_id = item.get("id")
        symbol = (item.get("symbol") or "").upper()
        name = item.get("name") or symbol
        if not cg_id or not symbol:
            continue

        asset = existing.get(cg_id)
        if asset is None:
            asset = Asset(coingecko_id=cg_id, symbol=symbol, name=name)
            session.add(asset)
            existing[cg_id] = asset
            assets_created += 1

        asset.symbol = symbol
        asset.name = name
        asset.market_cap = _to_float(item.get("market_cap"))
        asset.fdv = _to_float(item.get("fully_diluted_valuation"))
        asset.circulating_supply = _to_float(item.get("circulating_supply"))
        asset.total_supply = _to_float(item.get("total_supply"))
        asset.max_supply = _to_float(item.get("max_supply"))
        asset.market_cap_rank = item.get("market_cap_rank")
        asset.image_url = item.get("image")
        asset.asset_class = classify(symbol, name)
        asset.is_active = True
        await session.flush()

        market_cap = _to_float(item.get("market_cap"))
        fdv = _to_float(item.get("fully_diluted_valuation"))
        volume = _to_float(item.get("total_volume"))
        source_ts_raw = item.get("last_updated")
        source_ts: datetime | None = None
        if isinstance(source_ts_raw, str):
            try:
                source_ts = datetime.fromisoformat(source_ts_raw.replace("Z", "+00:00"))
            except ValueError:
                source_ts = None
        stale = bool(source_ts and (now - source_ts).total_seconds() > 3600)

        session.add(
            MarketTicker(
                asset_id=asset.id,
                provider="coingecko",
                price_usd=_to_float(item.get("current_price")),
                market_cap=market_cap,
                fdv=fdv,
                volume_24h=volume,
                price_change_1h=_to_float(
                    item.get("price_change_percentage_1h_in_currency")
                ),
                price_change_24h=_to_float(
                    item.get("price_change_percentage_24h_in_currency")
                    or item.get("price_change_percentage_24h")
                ),
                price_change_7d=_to_float(
                    item.get("price_change_percentage_7d_in_currency")
                ),
                volume_market_cap_ratio=(
                    volume / market_cap if volume is not None and market_cap else None
                ),
                volume_fdv_ratio=(volume / fdv if volume is not None and fdv else None),
                volume_data_stale=stale,
                source_timestamp=source_ts,
            )
        )
        tickers_written += 1

    await _mark_provider_synced(session, "coingecko")
    await session.commit()
    return {
        "records_processed": tickers_written,
        "assets_created": assets_created,
        "tickers_written": tickers_written,
    }


async def _get_or_resolve_canonical(
    session: AsyncSession, adapter: CCXTPublicAdapter, asset: Asset
) -> tuple[tuple[str, str] | None, AssetProviderMapping]:
    mapping = (
        await session.execute(
            select(AssetProviderMapping).where(
                AssetProviderMapping.asset_id == asset.id,
                AssetProviderMapping.provider == "ccxt_canonical",
            )
        )
    ).scalar_one_or_none()
    if mapping is not None:
        if mapping.exchange and mapping.provider_symbol:
            return (mapping.exchange, mapping.provider_symbol), mapping
        return None, mapping  # cached negative resolution

    resolved = await adapter.resolve_canonical_pair(asset.symbol)
    mapping = AssetProviderMapping(
        asset_id=asset.id,
        provider="ccxt_canonical",
        provider_asset_id=asset.symbol.upper(),
        provider_symbol=resolved[1] if resolved else None,
        exchange=resolved[0] if resolved else None,
        meta={}
        if resolved
        else {"skip_reason": "not_listed_on_priority_exchanges"},
    )
    session.add(mapping)
    await session.flush()
    return resolved, mapping


def _candle_insert(dialect_name: str) -> Any:
    return sqlite_insert if dialect_name == "sqlite" else pg_insert


async def upsert_candles(session: AsyncSession, rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    from app.models.candle import Candle

    dialect = session.bind.dialect.name if session.bind is not None else "postgresql"
    stmt = _candle_insert(dialect)(Candle).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["asset_id", "exchange", "timeframe", "timestamp"],
        set_={
            "open": stmt.excluded.open,
            "high": stmt.excluded.high,
            "low": stmt.excluded.low,
            "close": stmt.excluded.close,
            "volume": stmt.excluded.volume,
        },
    )
    await session.execute(stmt)
    return len(rows)


async def sync_candles(
    session: AsyncSession,
    adapter: CCXTPublicAdapter,
    settings: Settings,
    *,
    max_assets: int | None = None,
) -> dict[str, int]:
    """Tiered candle ingestion (decision #3):
    watchlist + top TOP_N_TIER1 -> tier-1 timeframes; rest -> tier-2."""
    universe = _UNIVERSE_SIZES.get(settings.universe.default_asset_universe, 500)
    limit = min(universe, max_assets) if max_assets else universe

    assets = (
        (
            await session.execute(
                select(Asset)
                .where(Asset.is_active.is_(True))
                .order_by(Asset.market_cap_rank.asc().nulls_last())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    watchlist_ids = set(
        (await session.execute(select(WatchlistItem.asset_id))).scalars().all()
    )

    # Preload all priority-exchange markets ONCE — later checks are
    # cache-only, so unsupported pairs skip in microseconds instead of
    # timing out per fetch (Phase 9.5 block H).
    await adapter.preload_markets()

    candles_written = 0
    assets_skipped = 0
    stablecoins_skipped = 0
    invalid_pairs = 0
    fetch_failures = 0
    api_calls = 0

    for index, asset in enumerate(assets):
        if skipped_for_candles(asset.asset_class):
            stablecoins_skipped += 1
            continue

        resolved, mapping = await _get_or_resolve_canonical(session, adapter, asset)
        if resolved is None:
            assets_skipped += 1
            continue
        exchange, pair = resolved

        # Validate the cached pair against freshly loaded markets — a pair
        # delisted since resolution must not trigger slow failing fetches.
        if not adapter.pair_available(exchange, pair):
            invalid_pairs += 1
            mapping.exchange = None
            mapping.provider_symbol = None
            mapping.meta = {
                **(mapping.meta or {}),
                "skip_reason": "pair_no_longer_listed",
                "previous_pair": f"{exchange}:{pair}",
            }
            continue

        tier1 = index < settings.universe.top_n_tier1 or asset.id in watchlist_ids
        timeframes = (
            settings.universe.tier1_timeframes if tier1 else settings.universe.tier2_timeframes
        )

        for timeframe in timeframes:
            try:
                raw = await adapter.fetch_ohlcv(
                    exchange, pair, timeframe,
                    limit=settings.universe.initial_candle_history,
                )
            except Exception:
                fetch_failures += 1
                logger.debug(
                    "OHLCV fetch failed for %s %s %s", exchange, pair, timeframe
                )
                await record_usage(session, "ccxt", requests=1, errors=1)
                continue
            api_calls += 1

            rows = [
                {
                    "asset_id": asset.id,
                    "exchange": exchange,
                    "timeframe": timeframe,
                    "timestamp": datetime.fromtimestamp(entry[0] / 1000, tz=UTC),
                    "open": entry[1],
                    "high": entry[2],
                    "low": entry[3],
                    "close": entry[4],
                    "volume": entry[5] if len(entry) > 5 else None,
                    "pair": pair,
                    "source": "ccxt",
                }
                for entry in raw
                if entry and entry[1] is not None
            ]
            candles_written += await upsert_candles(session, rows)

    if api_calls:
        await record_usage(session, "ccxt", requests=api_calls)
    if fetch_failures:
        # One aggregate line instead of per-pair noise.
        logger.warning("Candle sync: %d OHLCV fetches failed", fetch_failures)
    await _mark_provider_synced(session, "ccxt")
    await session.commit()
    return {
        "records_processed": candles_written,
        "candles_written": candles_written,
        "assets_skipped_no_canonical": assets_skipped,
        "stablecoins_skipped": stablecoins_skipped,
        "invalid_pairs": invalid_pairs,
        "fetch_failures": fetch_failures,
        "api_calls": api_calls,
    }
