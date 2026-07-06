"""'Needs Attention Today' aggregator (Phase 9.5 block A).

Everything here reuses existing stored data — no new external calls."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.asset import Asset
from app.models.market_ticker import MarketTicker
from app.models.technical import TechnicalScore
from app.models.watchlist_item import WatchlistItem
from app.services import alert_service, news_service
from app.services.scoring_service import latest_score_rows


async def _latest_tickers_with_assets(
    session: AsyncSession,
) -> list[tuple[Asset, MarketTicker]]:
    latest = (
        select(
            MarketTicker.asset_id.label("asset_id"),
            func.max(MarketTicker.created_at).label("max_created"),
        )
        .group_by(MarketTicker.asset_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(Asset, MarketTicker)
            .join(latest, latest.c.asset_id == Asset.id)
            .join(
                MarketTicker,
                and_(
                    MarketTicker.asset_id == latest.c.asset_id,
                    MarketTicker.created_at == latest.c.max_created,
                ),
            )
            .where(Asset.is_active.is_(True))
        )
    ).all()
    return [(r[0], r[1]) for r in rows]


async def _last_two_scores(
    session: AsyncSession,
) -> dict[uuid.UUID, list[Any]]:
    """asset_id -> [latest, previous?] AssetScore rows."""
    from app.models.asset_score import AssetScore

    rows = (
        (
            await session.execute(
                select(AssetScore).order_by(
                    AssetScore.asset_id, AssetScore.timestamp.desc()
                )
            )
        )
        .scalars()
        .all()
    )
    grouped: dict[uuid.UUID, list[Any]] = {}
    for row in rows:
        bucket = grouped.setdefault(row.asset_id, [])
        if len(bucket) < 2:
            bucket.append(row)
    return grouped


async def _improving_technical(
    session: AsyncSession, symbols: dict[uuid.UUID, str], min_delta: int = 8
) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(TechnicalScore)
                .where(TechnicalScore.timeframe == "4h")
                .order_by(TechnicalScore.asset_id, TechnicalScore.timestamp.desc())
            )
        )
        .scalars()
        .all()
    )
    grouped: dict[uuid.UUID, list[TechnicalScore]] = {}
    for row in rows:
        bucket = grouped.setdefault(row.asset_id, [])
        if len(bucket) < 2:
            bucket.append(row)
    improving = []
    for asset_id, pair in grouped.items():
        if len(pair) < 2:
            continue
        latest, prev = pair
        if latest.technical_score is None or prev.technical_score is None:
            continue
        delta = latest.technical_score - prev.technical_score
        if delta >= min_delta:
            improving.append(
                {
                    "symbol": symbols.get(asset_id, "?"),
                    "technical_score": latest.technical_score,
                    "delta": delta,
                }
            )
    improving.sort(key=lambda item: item["delta"], reverse=True)
    return improving[:6]


async def needs_attention(
    session: AsyncSession, settings: Settings
) -> dict[str, Any]:
    tickers = await _latest_tickers_with_assets(session)
    symbols = {asset.id: asset.symbol for asset, _ in tickers}
    scores = await latest_score_rows(session)

    min_volume = settings.liquidity.min_volume_24h_usd
    movers = [
        {
            "symbol": asset.symbol,
            "name": asset.name,
            "price_usd": float(ticker.price_usd) if ticker.price_usd is not None else None,
            "price_change_24h": float(ticker.price_change_24h),
            "volume_24h": float(ticker.volume_24h),
        }
        for asset, ticker in tickers
        if ticker.price_change_24h is not None
        and ticker.volume_24h is not None
        and float(ticker.volume_24h) >= min_volume
        and asset.asset_class != "stablecoin"
    ]
    movers.sort(key=lambda item: abs(item["price_change_24h"]), reverse=True)

    pumps = []
    for asset_id, row in scores.items():
        if "high_risk_pump" in (row.risk_flags or []):
            pumps.append(
                {
                    "symbol": symbols.get(asset_id, "?"),
                    "risk_score": row.risk_score,
                    "status": row.status,
                    "main_reason": row.main_reason,
                }
            )
    pumps.sort(key=lambda item: item["risk_score"] or 0, reverse=True)

    improving = await _improving_technical(session, symbols)
    high_impact = await news_service.high_impact_events(session, min_impact=65, limit=5)

    watch_ids = set(
        (await session.execute(select(WatchlistItem.asset_id))).scalars().all()
    )
    last_two = await _last_two_scores(session)
    watchlist_changes = []
    for asset_id in watch_ids:
        pair = last_two.get(asset_id, [])
        if len(pair) == 2 and pair[0].status != pair[1].status:
            watchlist_changes.append(
                {
                    "symbol": symbols.get(asset_id, "?"),
                    "from_status": pair[1].status,
                    "to_status": pair[0].status,
                }
            )

    recent_alerts = await alert_service.list_events(session, limit=5)

    return {
        "top_liquid_movers": movers[:6],
        "high_risk_pumps": pumps[:6],
        "improving_technical": improving,
        "high_impact_news": [event.model_dump() for event in high_impact],
        "watchlist_changes": watchlist_changes,
        "recent_alerts": [event.model_dump() for event in recent_alerts],
    }
