from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class WatchlistAddIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    note: str | None = Field(default=None, max_length=512)


class WatchlistItemOut(BaseModel):
    asset_id: str
    symbol: str
    name: str
    image_url: str | None = None
    price: float | None = None
    price_change_24h: float | None = None
    note: str | None = None
    added_at: datetime | None = None
