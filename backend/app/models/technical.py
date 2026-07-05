from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class TechnicalIndicator(Base):
    """Latest computed indicator row per (asset, timeframe, candle timestamp).
    One row is upserted per calculation run — history accumulates run by run."""

    __tablename__ = "technical_indicators"
    __table_args__ = (
        UniqueConstraint("asset_id", "timeframe", "timestamp"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    exchange: Mapped[str | None] = mapped_column(String(64))
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ema_20: Mapped[float | None] = mapped_column(Numeric(30, 12))
    ema_50: Mapped[float | None] = mapped_column(Numeric(30, 12))
    ema_200: Mapped[float | None] = mapped_column(Numeric(30, 12))
    sma_20: Mapped[float | None] = mapped_column(Numeric(30, 12))
    sma_50: Mapped[float | None] = mapped_column(Numeric(30, 12))
    rsi_14: Mapped[float | None] = mapped_column(Numeric(8, 4))
    macd: Mapped[float | None] = mapped_column(Numeric(30, 12))
    macd_signal: Mapped[float | None] = mapped_column(Numeric(30, 12))
    macd_histogram: Mapped[float | None] = mapped_column(Numeric(30, 12))
    atr_14: Mapped[float | None] = mapped_column(Numeric(30, 12))
    bollinger_upper: Mapped[float | None] = mapped_column(Numeric(30, 12))
    bollinger_middle: Mapped[float | None] = mapped_column(Numeric(30, 12))
    bollinger_lower: Mapped[float | None] = mapped_column(Numeric(30, 12))
    volume_ma_20: Mapped[float | None] = mapped_column(Numeric(30, 8))
    volume_spike_ratio: Mapped[float | None] = mapped_column(Numeric(12, 4))
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TechnicalScore(Base):
    __tablename__ = "technical_scores"
    __table_args__ = (
        UniqueConstraint("asset_id", "timeframe", "timestamp"),
        CheckConstraint(
            "technical_score >= 0 AND technical_score <= 100",
            name="score_range",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    technical_score: Mapped[int] = mapped_column(Integer, nullable=False)
    trend_state: Mapped[str] = mapped_column(String(16), nullable=False)
    momentum_state: Mapped[str] = mapped_column(String(16), nullable=False)
    volatility_state: Mapped[str] = mapped_column(String(16), nullable=False)
    volume_state: Mapped[str] = mapped_column(String(24), nullable=False)
    risk_flags: Mapped[list[str]] = mapped_column(JSONType, default=list)
    support_levels: Mapped[list[float]] = mapped_column(JSONType, default=list)
    resistance_levels: Mapped[list[float]] = mapped_column(JSONType, default=list)
    explanation: Mapped[list[str]] = mapped_column(JSONType, default=list)
    penalties: Mapped[list[str]] = mapped_column(JSONType, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
