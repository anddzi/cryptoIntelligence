from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candle import Candle
from app.schemas.candle import CandleOut, CandleSeriesOut
from app.services.market_service import get_asset_by_symbol


async def get_candles(
    session: AsyncSession,
    symbol: str,
    *,
    timeframe: str = "1h",
    limit: int = 300,
) -> CandleSeriesOut:
    asset = await get_asset_by_symbol(session, symbol)
    rows = (
        (
            await session.execute(
                select(Candle)
                .where(Candle.asset_id == asset.id, Candle.timeframe == timeframe)
                .order_by(Candle.timestamp.desc())
                .limit(min(limit, 1000))
            )
        )
        .scalars()
        .all()
    )
    rows = list(reversed(rows))
    return CandleSeriesOut(
        symbol=asset.symbol,
        exchange=rows[0].exchange if rows else None,
        pair=rows[0].pair if rows else None,
        timeframe=timeframe,
        candles=[
            CandleOut(
                timestamp=row.timestamp,
                open=float(row.open),
                high=float(row.high),
                low=float(row.low),
                close=float(row.close),
                volume=float(row.volume) if row.volume is not None else None,
            )
            for row in rows
        ],
    )
