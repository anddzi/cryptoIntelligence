from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Candle(Base):
    """OHLCV candles — TimescaleDB hypertable in production.

    Hypertables require the partition column (timestamp) in every unique
    index, so the primary key is composite; there is no surrogate id.
    """

    __tablename__ = "candles"
    __table_args__ = (
        Index("ix_candles_asset_tf_time", "asset_id", "timeframe", "timestamp"),
    )

    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    exchange: Mapped[str] = mapped_column(String(64), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String(8), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    open: Mapped[float] = mapped_column(Numeric(30, 12), nullable=False)
    high: Mapped[float] = mapped_column(Numeric(30, 12), nullable=False)
    low: Mapped[float] = mapped_column(Numeric(30, 12), nullable=False)
    close: Mapped[float] = mapped_column(Numeric(30, 12), nullable=False)
    volume: Mapped[float | None] = mapped_column(Numeric(30, 8))
    pair: Mapped[str | None] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="ccxt")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
