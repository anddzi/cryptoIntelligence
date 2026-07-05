from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import Settings, get_settings
from app.core.security import require_auth
from app.schemas.asset import AssetDetailOut, AssetListOut
from app.services import market_service

router = APIRouter(
    prefix="/api/assets", tags=["assets"], dependencies=[Depends(require_auth)]
)


@router.get("", response_model=AssetListOut)
async def list_assets(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    search: str | None = None,
    session: AsyncSession = Depends(get_db),
) -> AssetListOut:
    return await market_service.list_assets(
        session, limit=limit, offset=offset, search=search
    )


@router.get("/{symbol}", response_model=AssetDetailOut)
async def asset_detail(
    symbol: str,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AssetDetailOut:
    return await market_service.asset_detail(session, settings, symbol)
