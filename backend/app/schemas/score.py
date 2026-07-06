from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ScoreOut(BaseModel):
    symbol: str
    timestamp: datetime
    technical_score: int | None = None
    fundamental_score: int | None = None
    news_score: int | None = None
    quant_score: int | None = None
    macro_score: int | None = None
    liquidity_score: int | None = None
    risk_score: int | None = None
    confidence_score: int | None = None
    overall_score: int | None = None
    status: str | None = None
    main_reason: str | None = None
    components_included: list[str] = []
    required_confirmation: list[str] = []
    risk_flags: list[str] = []
    explanation: dict[str, Any] = {}
    summary: dict[str, Any] = {}


class TopScoreRow(BaseModel):
    symbol: str
    name: str
    overall_score: int | None = None
    status: str | None = None
    confidence_score: int | None = None
    risk_score: int | None = None
    main_reason: str | None = None
