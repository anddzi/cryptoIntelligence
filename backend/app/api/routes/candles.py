from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.candle import CandleSeriesOut
from app.services import candle_service

router = APIRouter(
    prefix="/api/candles", tags=["candles"], dependencies=[Depends(require_auth)]
)


@router.get("/{symbol}", response_model=CandleSeriesOut)
async def candles(
    symbol: str,
    timeframe: str = Query(default="1h", pattern="^(15m|1h|4h|1d)$"),
    limit: int = Query(default=300, ge=1, le=1000),
    session: AsyncSession = Depends(get_db),
) -> CandleSeriesOut:
    return await candle_service.get_candles(
        session, symbol, timeframe=timeframe, limit=limit
    )
