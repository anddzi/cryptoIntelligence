from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.watchlist import WatchlistAddIn, WatchlistItemOut
from app.services import watchlist_service

router = APIRouter(
    prefix="/api/watchlist", tags=["watchlist"], dependencies=[Depends(require_auth)]
)


@router.get("", response_model=list[WatchlistItemOut])
async def list_watchlist(session: AsyncSession = Depends(get_db)) -> list[WatchlistItemOut]:
    return await watchlist_service.list_watchlist(session)


@router.post("", response_model=WatchlistItemOut)
async def add_item(
    payload: WatchlistAddIn, session: AsyncSession = Depends(get_db)
) -> WatchlistItemOut:
    return await watchlist_service.add_to_watchlist(session, payload.symbol, payload.note)


@router.delete("/{asset_id}", status_code=204, response_class=Response)
async def remove_item(asset_id: str, session: AsyncSession = Depends(get_db)) -> Response:
    await watchlist_service.remove_from_watchlist(session, asset_id)
    return Response(status_code=204)
