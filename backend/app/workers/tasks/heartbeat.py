from __future__ import annotations

from app.workers.celery_app import celery_app
from app.workers.decorators import tracked_job


@celery_app.task(name="app.workers.tasks.heartbeat.heartbeat")
@tracked_job("heartbeat")
def heartbeat() -> dict[str, int | bool]:
    """No-op scheduled task proving worker + beat + job_runs observability."""
    return {"ok": True, "records_processed": 0}
