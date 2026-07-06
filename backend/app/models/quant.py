from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, Numeric, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class QuantMetric(Base):
    __tablename__ = "quant_metrics"
    __table_args__ = (UniqueConstraint("asset_id", "timeframe", "timestamp"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    momentum_score: Mapped[int | None] = mapped_column(Integer)
    market_rank: Mapped[int | None] = mapped_column(Integer)
    relative_strength_btc: Mapped[float | None] = mapped_column(Numeric)
    relative_strength_eth: Mapped[float | None] = mapped_column(Numeric)
    correlation_btc: Mapped[float | None] = mapped_column(Numeric)
    beta_btc: Mapped[float | None] = mapped_column(Numeric)
    overextension_score: Mapped[int | None] = mapped_column(Integer)
    anomaly_score: Mapped[int | None] = mapped_column(Integer)
    anomaly_type: Mapped[str | None] = mapped_column(String(48))
    quant_score: Mapped[int | None] = mapped_column(Integer)
    explanation: Mapped[list[str]] = mapped_column(JSONType, default=list)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
