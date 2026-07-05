from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.models.market_ticker import MarketTicker
from app.models.watchlist_item import WatchlistItem
from app.schemas.watchlist import WatchlistItemOut
from app.services.market_service import get_asset_by_symbol


async def list_watchlist(session: AsyncSession) -> list[WatchlistItemOut]:
    from app.models.asset import Asset

    items = (
        (
            await session.execute(
                select(WatchlistItem, Asset)
                .join(Asset, Asset.id == WatchlistItem.asset_id)
                .order_by(WatchlistItem.created_at.desc())
            )
        )
        .all()
    )
    out: list[WatchlistItemOut] = []
    for item, asset in items:
        ticker = (
            await session.execute(
                select(MarketTicker)
                .where(MarketTicker.asset_id == asset.id)
                .order_by(MarketTicker.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        out.append(
            WatchlistItemOut(
                asset_id=str(asset.id),
                symbol=asset.symbol,
                name=asset.name,
                image_url=asset.image_url,
                price=(
                    float(ticker.price_usd)
                    if ticker is not None and ticker.price_usd is not None
                    else None
                ),
                price_change_24h=(
                    float(ticker.price_change_24h)
                    if ticker is not None and ticker.price_change_24h is not None
                    else None
                ),
                note=item.note,
                added_at=item.created_at,
            )
        )
    return out


async def add_to_watchlist(
    session: AsyncSession, symbol: str, note: str | None = None
) -> WatchlistItemOut:
    asset = await get_asset_by_symbol(session, symbol)
    existing = (
        await session.execute(
            select(WatchlistItem).where(WatchlistItem.asset_id == asset.id)
        )
    ).scalar_one_or_none()
    if existing is None:
        session.add(WatchlistItem(asset_id=asset.id, note=note))
        await session.commit()
    return WatchlistItemOut(
        asset_id=str(asset.id), symbol=asset.symbol, name=asset.name, note=note
    )


async def remove_from_watchlist(session: AsyncSession, asset_id: str) -> None:
    try:
        parsed = uuid.UUID(asset_id)
    except ValueError as exc:
        raise APIError("invalid_asset_id", "asset_id must be a UUID.", 400) from exc
    result = await session.execute(
        delete(WatchlistItem).where(WatchlistItem.asset_id == parsed)
    )
    await session.commit()
    if result.rowcount == 0:
        raise APIError("watchlist_item_not_found", "Asset is not in the watchlist.", 404)
