from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CandleOut(BaseModel):
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float | None = None


class CandleSeriesOut(BaseModel):
    symbol: str
    exchange: str | None = None
    pair: str | None = None
    timeframe: str
    candles: list[CandleOut]
