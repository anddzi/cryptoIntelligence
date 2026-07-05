from __future__ import annotations

import asyncio

from app.services import alert_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run() -> dict[str, int]:
    async with worker_session() as session:
        return await alert_service.evaluate_all(session)


@celery_app.task(name="app.workers.tasks.alerts.evaluate_alerts")
@tracked_job("evaluate_alerts")
def evaluate_alerts() -> dict[str, int]:
    return asyncio.run(_run())
