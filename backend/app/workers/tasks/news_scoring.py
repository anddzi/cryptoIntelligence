"""Scheduled news + scoring jobs (Phases 6-7)."""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.integrations.rss_feed import RSSFeedAdapter
from app.models.integration import Integration
from app.services import news_service, scoring_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run_sync_news() -> dict[str, int]:
    async with worker_session() as session:
        row = (
            await session.execute(
                select(Integration).where(Integration.provider == "rss")
            )
        ).scalar_one_or_none()
        if row is not None and not row.enabled:
            return {"records_processed": 0, "skipped_disabled": 1}
        feeds = (row.non_secret_config or {}).get("feeds") if row else None
        adapter = RSSFeedAdapter(feeds=feeds)
        articles, failures = await adapter.fetch_all()
        result = await news_service.ingest_articles(session, articles)
        result["feed_failures"] = failures
        return result


@celery_app.task(name="app.workers.tasks.news_scoring.sync_news")
@tracked_job("sync_news", provider="rss")
def sync_news() -> dict[str, int]:
    return asyncio.run(_run_sync_news())


async def _run_calculate_scores() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        return await scoring_service.calculate_all(session, settings)


@celery_app.task(name="app.workers.tasks.news_scoring.calculate_scores")
@tracked_job("calculate_scores")
def calculate_scores() -> dict[str, int]:
    return asyncio.run(_run_calculate_scores())
