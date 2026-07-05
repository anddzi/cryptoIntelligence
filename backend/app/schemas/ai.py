from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DeepAnalysisOut(BaseModel):
    """Strict schema the AI must satisfy (00_PROJECT_INSTRUCTIONS)."""

    asset: str
    status: str
    confidence: int = Field(ge=0, le=100)
    summary: str
    bullish_factors: list[str] = []
    bearish_factors: list[str] = []
    risk_factors: list[str] = []
    missing_data: list[str] = []
    what_to_watch: list[str] = []
    invalidation_conditions: list[str] = []
    time_horizon: str = "short-term"
    market_regime_context: str = ""
    decision_support_note: str = ""


class DeepAnalysisRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    time_horizon: str = Field(default="short-term", pattern="^(short|medium|long)-term$")
    force_refresh: bool = False


class DeepAnalysisResponse(BaseModel):
    analysis_id: str
    cached: bool
    output: dict[str, Any]
    token_usage: dict[str, Any] = {}


class AnalysisRecordOut(BaseModel):
    analysis_id: str
    asset_id: str | None = None
    analysis_type: str
    model: str
    status: str
    created_at: Any
    expires_at: Any = None
    output: dict[str, Any] | None = None
    error_message: str | None = None
