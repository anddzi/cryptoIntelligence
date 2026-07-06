from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Boolean, Index, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin


class Asset(TimestampMixin, Base):
    __tablename__ = "assets"
    __table_args__ = (
        Index("ix_assets_symbol", "symbol"),
        Index("ix_assets_market_cap", "market_cap"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    coingecko_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    category: Mapped[str | None] = mapped_column(String(128))
    asset_type: Mapped[str] = mapped_column(String(32), default="crypto", nullable=False)
    asset_class: Mapped[str] = mapped_column(
        String(32), default="unknown", nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    market_cap: Mapped[float | None] = mapped_column(Numeric(30, 2))
    fdv: Mapped[float | None] = mapped_column(Numeric(30, 2))
    circulating_supply: Mapped[float | None] = mapped_column(Numeric(38, 8))
    total_supply: Mapped[float | None] = mapped_column(Numeric(38, 8))
    max_supply: Mapped[float | None] = mapped_column(Numeric(38, 8))
    market_cap_rank: Mapped[int | None]
    homepage_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)


class AssetProviderMapping(TimestampMixin, Base):
    """Maps assets across providers; also stores the resolved canonical
    exchange/pair for candles (decision #8)."""

    __tablename__ = "asset_provider_mappings"
    __table_args__ = (
        UniqueConstraint("provider", "provider_asset_id", "exchange"),
        Index("ix_apm_asset", "asset_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_asset_id: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_symbol: Mapped[str | None] = mapped_column(String(64))
    exchange: Mapped[str | None] = mapped_column(String(64))
    meta: Mapped[dict[str, Any]] = mapped_column("metadata", JSONType, default=dict)
