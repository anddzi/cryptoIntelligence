"""GET /api/health — the only unauthenticated route.

Exposes ok/degraded booleans and a version string only. No provider names,
no counts, no configuration detail.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_redis
from app.core.config import Settings, get_settings
from app.schemas.health import HealthOut
from app.services.health_service import check_health

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthOut)
async def health(
    session: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> HealthOut:
    return await check_health(session, redis_client, settings)
