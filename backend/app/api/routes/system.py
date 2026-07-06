from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_redis
from app.core.security import require_auth
from app.services import system_service

router = APIRouter(
    prefix="/api/system", tags=["system"], dependencies=[Depends(require_auth)]
)


@router.get("/jobs")
async def jobs(
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    return await system_service.recent_jobs(session, limit=limit)


@router.get("/data-status")
async def data_status(session: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    return await system_service.data_status(session)


@router.post("/jobs/{job_name}/run")
async def run_job(
    job_name: str, redis_client: Redis = Depends(get_redis)
) -> dict[str, Any]:
    return await system_service.trigger_job(redis_client, job_name)
