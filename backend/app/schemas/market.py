from __future__ import annotations

from pydantic import BaseModel


class ScreenerRow(BaseModel):
    asset_id: str
    symbol: str
    name: str
    asset_class: str = "crypto"
    image_url: str | None = None
    price: float | None = None
    price_change_1h: float | None = None
    price_change_24h: float | None = None
    price_change_7d: float | None = None
    volume_24h: float | None = None
    market_cap: float | None = None
    fdv: float | None = None
    volume_market_cap_ratio: float | None = None
    technical_score: int | None = None  # latest 4h score (Phase 4)
    overall_score: int | None = None  # combined score (Phase 7)
    liquidity_score: int | None = None
    risk_score: int | None = None
    trend_state: str | None = None
    momentum_state: str | None = None
    volume_state: str | None = None
    has_recent_news: bool = False
    risk_flags: list[str] = []
    status: str | None = None  # Scoring Engine status (Phase 7)
    in_watchlist: bool = False


class ScreenerOut(BaseModel):
    rows: list[ScreenerRow]
    total: int


class MoverOut(BaseModel):
    symbol: str
    name: str
    price: float | None = None
    price_change_24h: float | None = None


class MarketOverviewOut(BaseModel):
    total_market_cap: float | None = None
    total_volume_24h: float | None = None
    btc_dominance: float | None = None
    assets_tracked: int = 0
    market_regime: str = "unavailable"  # proper module arrives post-MVP (decision #6)
    top_gainers: list[MoverOut] = []
    top_losers: list[MoverOut] = []
    last_sync: str | None = None
