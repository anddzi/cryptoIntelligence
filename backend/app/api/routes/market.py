from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import Settings, get_settings
from app.core.security import require_auth
from app.schemas.market import MarketOverviewOut, ScreenerOut
from app.services import market_service

router = APIRouter(
    prefix="/api/market", tags=["market"], dependencies=[Depends(require_auth)]
)


@router.get("/overview", response_model=MarketOverviewOut)
async def market_overview(
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MarketOverviewOut:
    return await market_service.overview(session, settings)


@router.get("/screener", response_model=ScreenerOut)
async def screener(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: str | None = None,
    min_market_cap: float | None = Query(default=None, ge=0),
    max_market_cap: float | None = Query(default=None, ge=0),
    min_volume: float | None = Query(default=None, ge=0),
    watchlist_only: bool = False,
    exclude_low_liquidity: bool = False,
    sort: str = "market_cap",
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ScreenerOut:
    return await market_service.screener(
        session,
        settings,
        limit=limit,
        offset=offset,
        search=search,
        min_market_cap=min_market_cap,
        max_market_cap=max_market_cap,
        min_volume=min_volume,
        watchlist_only=watchlist_only,
        exclude_low_liquidity=exclude_low_liquidity,
        sort=sort,
        order=order,
    )
