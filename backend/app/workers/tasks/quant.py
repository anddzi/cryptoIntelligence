from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.services import quant_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        return await quant_service.calculate_all(session, settings)


@celery_app.task(name="app.workers.tasks.quant.calculate_quant")
@tracked_job("calculate_quant")
def calculate_quant() -> dict[str, int]:
    return asyncio.run(_run())
