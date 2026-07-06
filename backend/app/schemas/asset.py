from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class AssetOut(BaseModel):
    id: str
    symbol: str
    name: str
    asset_class: str = "crypto"
    coingecko_id: str | None = None
    category: str | None = None
    market_cap_rank: int | None = None
    market_cap: float | None = None
    fdv: float | None = None
    circulating_supply: float | None = None
    total_supply: float | None = None
    max_supply: float | None = None
    image_url: str | None = None
    homepage_url: str | None = None
    is_active: bool = True


class TickerOut(BaseModel):
    price_usd: float | None = None
    market_cap: float | None = None
    fdv: float | None = None
    volume_24h: float | None = None
    price_change_1h: float | None = None
    price_change_24h: float | None = None
    price_change_7d: float | None = None
    volume_market_cap_ratio: float | None = None
    volume_fdv_ratio: float | None = None
    volume_data_stale: bool = False
    source_timestamp: datetime | None = None
    created_at: datetime | None = None


class CanonicalSourceOut(BaseModel):
    exchange: str
    pair: str


class AssetDetailOut(BaseModel):
    asset: AssetOut
    ticker: TickerOut | None = None
    canonical_source: CanonicalSourceOut | None = None
    in_watchlist: bool = False
    risk_flags: list[str] = []
    # Placeholders until their phases land (never invented — decision #6):
    market_regime: str = "unavailable"
    status: str | None = None
    main_reason: str | None = None


class AssetListOut(BaseModel):
    rows: list[AssetOut]
    total: int
