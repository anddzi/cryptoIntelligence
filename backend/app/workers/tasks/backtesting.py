from __future__ import annotations

import asyncio

from app.services import backtest_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run() -> dict[str, int]:
    async with worker_session() as session:
        return await backtest_service.update_future_returns(session)


@celery_app.task(name="app.workers.tasks.backtesting.update_signal_returns")
@tracked_job("update_signal_returns")
def update_signal_returns() -> dict[str, int]:
    return asyncio.run(_run())
