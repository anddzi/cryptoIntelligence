from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TechnicalOut(BaseModel):
    symbol: str
    timeframe: str
    timestamp: datetime | None = None
    technical_score: int
    trend: str
    momentum: str
    volatility: str
    volume_state: str
    indicators: dict[str, float | None] = {}
    support_levels: list[float] = []
    resistance_levels: list[float] = []
    risk_flags: list[str] = []
    explanation: list[str] = []
    penalties: list[str] = []
