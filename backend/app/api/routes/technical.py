from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.technical import TechnicalOut
from app.services import technical_service

router = APIRouter(
    prefix="/api/technical", tags=["technical"], dependencies=[Depends(require_auth)]
)


@router.get("/{symbol}", response_model=TechnicalOut)
async def technical(
    symbol: str,
    timeframe: str = Query(default="4h", pattern="^(15m|1h|4h|1d)$"),
    session: AsyncSession = Depends(get_db),
) -> TechnicalOut:
    return await technical_service.get_technical(session, symbol, timeframe)
