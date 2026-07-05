from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class NewsArticleOut(BaseModel):
    id: str
    title: str
    url: str
    source_name: str | None = None
    published_at: datetime | None = None
    credibility_score: int | None = None


class NewsEventOut(BaseModel):
    event_id: str
    title: str
    event_type: str | None = None
    sentiment: str | None = None
    impact_score: int | None = None
    confidence_score: int | None = None
    is_confirmed: bool = False
    is_rumor: bool = False
    primary_source: str | None = None
    sources_count: int = 1
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    affected_assets: list[dict[str, Any]] = []
