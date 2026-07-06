from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.services import regime_service

router = APIRouter(
    prefix="/api/global", tags=["global"], dependencies=[Depends(require_auth)]
)


@router.get("/regime")
async def regime(session: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    snapshot = await regime_service.latest_regime(session)
    return regime_service.regime_out(snapshot)


@router.get("/events")
async def events(
    upcoming: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    return await regime_service.list_macro_events(
        session, upcoming_only=upcoming, limit=limit
    )
