from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.services import quant_service

router = APIRouter(
    prefix="/api/quant", tags=["quant"], dependencies=[Depends(require_auth)]
)


@router.get("/overview")
async def overview(session: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await quant_service.quant_overview(session)


@router.get("/{symbol}")
async def quant(symbol: str, session: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await quant_service.get_quant(session, symbol)
