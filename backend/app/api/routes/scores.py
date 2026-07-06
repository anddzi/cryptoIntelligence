from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.score import ScoreOut, TopScoreRow
from app.services import scoring_service

router = APIRouter(
    prefix="/api/scores", tags=["scores"], dependencies=[Depends(require_auth)]
)


@router.get("/top", response_model=list[TopScoreRow])
async def top(
    status: str | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    limit: int = Query(default=20, ge=1, le=100),
    include_stablecoins: bool = False,
    session: AsyncSession = Depends(get_db),
) -> list[TopScoreRow]:
    return await scoring_service.top_scores(
        session,
        status=status,
        min_score=min_score,
        limit=limit,
        include_stablecoins=include_stablecoins,
    )


@router.get("/{symbol}", response_model=ScoreOut)
async def score(symbol: str, session: AsyncSession = Depends(get_db)) -> ScoreOut:
    return await scoring_service.get_score(session, symbol)
