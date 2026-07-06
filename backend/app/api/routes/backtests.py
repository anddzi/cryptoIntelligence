from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.services import backtest_service

router = APIRouter(
    prefix="/api/backtests", tags=["backtests"], dependencies=[Depends(require_auth)]
)


class BacktestRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    strategy: dict[str, Any]
    period_days: int = Field(default=90, ge=1, le=365)


def _run_out(run: Any) -> dict[str, Any]:
    return {
        "run_id": str(run.id),
        "name": run.name,
        "strategy": dict(run.strategy),
        "period_start": run.period_start,
        "period_end": run.period_end,
        "status": run.status,
        "metrics": dict(run.metrics),
        "created_at": run.created_at,
    }


@router.get("/validation")
async def validation(session: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    return await backtest_service.validation_stats(session)


@router.get("/runs")
async def runs(
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    return [_run_out(r) for r in await backtest_service.list_runs(session, limit=limit)]


@router.post("/runs")
async def create_run(
    payload: BacktestRequest, session: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    run = await backtest_service.run_backtest(
        session,
        name=payload.name,
        strategy=payload.strategy,
        period_days=payload.period_days,
    )
    return _run_out(run)


@router.get("/runs/{run_id}")
async def run_detail(
    run_id: str, session: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    return _run_out(await backtest_service.get_run(session, run_id))
