from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.news import NewsArticleOut, NewsEventOut
from app.services import news_service

router = APIRouter(
    prefix="/api/news", tags=["news"], dependencies=[Depends(require_auth)]
)


@router.get("/articles", response_model=list[NewsArticleOut])
async def articles(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db),
) -> list[NewsArticleOut]:
    return await news_service.list_articles(session, limit=limit, offset=offset)


@router.get("/events", response_model=list[NewsEventOut])
async def events(
    asset: str | None = None,
    event_type: str | None = None,
    min_impact: int | None = Query(default=None, ge=0, le=100),
    max_impact: int | None = Query(default=None, ge=0, le=100),
    confirmed: bool | None = None,
    sentiment: str | None = Query(default=None, pattern="^(bullish|bearish|neutral|mixed)$"),
    source: str | None = None,
    window_hours: int | None = Query(default=None, ge=1, le=24 * 90),
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> list[NewsEventOut]:
    return await news_service.list_events(
        session,
        asset_symbol=asset,
        event_type=event_type,
        min_impact=min_impact,
        max_impact=max_impact,
        confirmed=confirmed,
        sentiment=sentiment,
        source=source,
        window_hours=window_hours,
        limit=limit,
    )


@router.get("/events/{event_id}", response_model=NewsEventOut)
async def event_detail(
    event_id: str, session: AsyncSession = Depends(get_db)
) -> NewsEventOut:
    return await news_service.get_event(session, event_id)


@router.get("/assets/{symbol}", response_model=list[NewsEventOut])
async def asset_news(
    symbol: str,
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> list[NewsEventOut]:
    return await news_service.list_events(session, asset_symbol=symbol, limit=limit)
