from __future__ import annotations

import asyncio

from app.services import technical_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run() -> dict[str, int]:
    async with worker_session() as session:
        return await technical_service.calculate_all(session)


@celery_app.task(name="app.workers.tasks.technical.calculate_technical")
@tracked_job("calculate_technical")
def calculate_technical() -> dict[str, int]:
    return asyncio.run(_run())
