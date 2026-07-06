from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Numeric, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class SignalHistory(Base):
    """Every status transition is recorded with the features that produced
    it. Future returns are filled ONLY after the window has elapsed —
    look-ahead is structurally impossible (Phase 12)."""

    __tablename__ = "signal_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    signal_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    signal_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    entry_price: Mapped[float | None] = mapped_column(Numeric)
    features: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    future_return_4h: Mapped[float | None] = mapped_column(Numeric)
    future_return_24h: Mapped[float | None] = mapped_column(Numeric)
    future_return_7d: Mapped[float | None] = mapped_column(Numeric)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    strategy: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="completed", nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
