from __future__ import annotations

import logging

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.schemas.health import HealthOut

logger = logging.getLogger(__name__)


async def check_health(session: AsyncSession, redis_client: Redis, settings: Settings) -> HealthOut:
    database = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Database health check failed")
        database = "error"

    redis_status = "ok"
    try:
        await redis_client.ping()
    except Exception:
        logger.exception("Redis health check failed")
        redis_status = "error"

    status = "ok" if database == "ok" and redis_status == "ok" else "degraded"
    return HealthOut(
        status=status,
        database=database,
        redis=redis_status,
        version=settings.app.app_version,
    )
