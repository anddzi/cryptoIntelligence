from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MarketTicker(Base):
    """Append-only ticker snapshots. Includes the liquidity metric slots
    required by docs/liquidity_filter.md (null when unknown — never invented)."""

    __tablename__ = "market_tickers"
    __table_args__ = (
        Index("ix_market_tickers_asset_created", "asset_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    price_usd: Mapped[float | None] = mapped_column(Numeric(30, 12))
    market_cap: Mapped[float | None] = mapped_column(Numeric(30, 2))
    fdv: Mapped[float | None] = mapped_column(Numeric(30, 2))
    volume_24h: Mapped[float | None] = mapped_column(Numeric(30, 2))
    price_change_1h: Mapped[float | None] = mapped_column(Numeric(12, 4))
    price_change_24h: Mapped[float | None] = mapped_column(Numeric(12, 4))
    price_change_7d: Mapped[float | None] = mapped_column(Numeric(12, 4))
    volume_market_cap_ratio: Mapped[float | None] = mapped_column(Numeric(14, 6))
    volume_fdv_ratio: Mapped[float | None] = mapped_column(Numeric(14, 6))
    volume_7d_avg: Mapped[float | None] = mapped_column(Numeric(30, 2))
    volume_30d_avg: Mapped[float | None] = mapped_column(Numeric(30, 2))
    exchange_count: Mapped[int | None]
    single_exchange_volume_share: Mapped[float | None] = mapped_column(Numeric(6, 4))
    volume_data_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
