from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class MacroEvent(Base):
    """Economic / political / Fed events (Phase 10). Rows arrive from
    optional adapters; the table existing without data is a valid state."""

    __tablename__ = "macro_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    event_name: Mapped[str] = mapped_column(Text, nullable=False)
    country: Mapped[str | None] = mapped_column(String(8))
    event_type: Mapped[str | None] = mapped_column(String(32))
    scheduled_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    actual_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    previous_value: Mapped[float | None] = mapped_column(Numeric)
    forecast_value: Mapped[float | None] = mapped_column(Numeric)
    actual_value: Mapped[float | None] = mapped_column(Numeric)
    surprise_value: Mapped[float | None] = mapped_column(Numeric)
    importance: Mapped[int | None] = mapped_column(Integer)  # 1..5
    sentiment: Mapped[str | None] = mapped_column(String(16))
    expected_impact: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MarketRegimeSnapshot(Base):
    __tablename__ = "market_regime_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, unique=True
    )
    regime: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence_score: Mapped[int | None] = mapped_column(Integer)
    crypto_trend_score: Mapped[int | None] = mapped_column(Integer)
    breadth_score: Mapped[int | None] = mapped_column(Integer)
    volatility_score: Mapped[int | None] = mapped_column(Integer)
    macro_risk_score: Mapped[int | None] = mapped_column(Integer)
    explanation: Mapped[list[str]] = mapped_column(JSONType, default=list)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SocialPost(Base):
    """Curated X/Twitter posts (Phase 10). Module is fully optional —
    without an X key the table simply stays empty."""

    __tablename__ = "social_posts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="x")
    external_id: Mapped[str] = mapped_column(String(64), nullable=False)
    account_handle: Mapped[str | None] = mapped_column(String(64), index=True)
    account_name: Mapped[str | None] = mapped_column(String(128))
    account_group: Mapped[str | None] = mapped_column(String(32))
    account_authority_score: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    post_class: Mapped[str | None] = mapped_column(String(32))
    is_rumor: Mapped[bool] = mapped_column(default=False, nullable=False)
    virality_score: Mapped[int | None] = mapped_column(Integer)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)

    __table_args__ = (UniqueConstraint("provider", "external_id"),)
