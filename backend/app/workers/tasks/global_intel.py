"""Phase 10 jobs: market regime + optional curated X sync."""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.integrations.x_adapter import DEFAULT_ACCOUNTS, XAdapter
from app.models.integration import Integration
from app.services import regime_service, social_service
from app.services.integration_service import get_decrypted_secret
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run_regime() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        snapshot = await regime_service.compute_regime(session, settings)
        return {"records_processed": 1, "regime": 1, "confidence": snapshot.confidence_score or 0}


@celery_app.task(name="app.workers.tasks.global_intel.calculate_regime")
@tracked_job("calculate_regime")
def calculate_regime() -> dict[str, int]:
    return asyncio.run(_run_regime())


async def _run_x_sync() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        row = (
            await session.execute(select(Integration).where(Integration.provider == "x"))
        ).scalar_one_or_none()
        if row is None or not row.enabled:
            return {"records_processed": 0, "skipped_disabled": 1}
        secrets = await get_decrypted_secret(session, settings, "x")
        token = (secrets or {}).get("bearer_token") or (secrets or {}).get("key")
        if not token:
            return {"records_processed": 0, "skipped_no_key": 1}
        accounts = (row.non_secret_config or {}).get("accounts") or DEFAULT_ACCOUNTS
        adapter = XAdapter(bearer_token=token)
        posts = []
        for account in accounts:
            posts.extend(await adapter.fetch_account_posts(account))
        return await social_service.ingest_posts(session, posts)


@celery_app.task(name="app.workers.tasks.global_intel.sync_x_posts")
@tracked_job("sync_x_posts", provider="x")
def sync_x_posts() -> dict[str, int]:
    return asyncio.run(_run_x_sync())
