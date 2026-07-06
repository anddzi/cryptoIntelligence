from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType


class AssetScore(Base):
    """Combined decision-support scores. One row per (asset, hour bucket) —
    upserted within the bucket, so history accumulates hourly."""

    __tablename__ = "asset_scores"
    __table_args__ = (UniqueConstraint("asset_id", "timestamp"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    technical_score: Mapped[int | None] = mapped_column(Integer)
    fundamental_score: Mapped[int | None] = mapped_column(Integer)
    news_score: Mapped[int | None] = mapped_column(Integer)
    liquidity_score: Mapped[int | None] = mapped_column(Integer)
    quant_score: Mapped[int | None] = mapped_column(Integer)
    macro_score: Mapped[int | None] = mapped_column(Integer)
    social_score: Mapped[int | None] = mapped_column(Integer)
    risk_score: Mapped[int | None] = mapped_column(Integer)
    confidence_score: Mapped[int | None] = mapped_column(Integer)
    overall_score: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str | None] = mapped_column(String(32))
    main_reason: Mapped[str | None] = mapped_column(Text)
    components_included: Mapped[list[str]] = mapped_column(JSONType, default=list)
    required_confirmation: Mapped[list[str]] = mapped_column(JSONType, default=list)
    risk_flags: Mapped[list[str]] = mapped_column(JSONType, default=list)
    explanation: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
