from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.services import social_service

router = APIRouter(
    prefix="/api/social", tags=["social"], dependencies=[Depends(require_auth)]
)


@router.get("/narratives")
async def narratives(
    window_hours: int = Query(default=48, ge=1, le=24 * 14),
    limit: int = Query(default=12, ge=1, le=50),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    return await social_service.narratives(
        session, window_hours=window_hours, limit=limit
    )


@router.get("/posts")
async def posts(
    account: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    return await social_service.list_posts(session, account=account, limit=limit)
