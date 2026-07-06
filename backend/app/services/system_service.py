"""System / Jobs service (Phase 9.5 block G): job history, data status,
manual job triggers that enqueue the EXISTING Celery tasks."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.models.asset import Asset, AssetProviderMapping
from app.models.candle import Candle
from app.models.integration import Integration
from app.models.job_run import JobRun
from app.services.rate_limit import increment_and_check
from app.workers.celery_app import celery_app

# Whitelist: UI job name -> existing Celery task. Nothing else can be enqueued.
JOB_TASKS: dict[str, str] = {
    "market_sync": "app.workers.tasks.market_sync.sync_markets",
    "candle_sync": "app.workers.tasks.market_sync.sync_candles",
    "technical": "app.workers.tasks.technical.calculate_technical",
    "news_sync": "app.workers.tasks.news_scoring.sync_news",
    "calculate_scores": "app.workers.tasks.news_scoring.calculate_scores",
    "evaluate_alerts": "app.workers.tasks.alerts.evaluate_alerts",
    "calculate_regime": "app.workers.tasks.global_intel.calculate_regime",
    "calculate_quant": "app.workers.tasks.quant.calculate_quant",
    "update_signal_returns": "app.workers.tasks.backtesting.update_signal_returns",
}

JOB_LABELS: dict[str, str] = {
    "sync_markets": "Market data sync",
    "sync_candles": "Candle sync",
    "calculate_technical": "Technical analysis",
    "sync_news": "News sync",
    "calculate_scores": "Score calculation",
    "evaluate_alerts": "Alert evaluation",
    "heartbeat": "Worker heartbeat",
    "calculate_regime": "Market regime",
    "calculate_quant": "Quant metrics",
    "sync_x_posts": "X/Twitter sync",
    "update_signal_returns": "Signal returns update",
}


async def recent_jobs(session: AsyncSession, limit: int = 30) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(JobRun).order_by(JobRun.started_at.desc()).limit(min(limit, 100))
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "job_name": row.job_name,
            "label": JOB_LABELS.get(row.job_name, row.job_name),
            "status": row.status,
            "started_at": row.started_at,
            "finished_at": row.finished_at,
            "duration_ms": row.duration_ms,
            "provider": row.provider,
            "records_processed": row.records_processed,
            "error_message": row.error_message,
        }
        for row in rows
    ]


async def data_status(session: AsyncSession) -> dict[str, Any]:
    last_success: dict[str, datetime | None] = {}
    for job_name in (
        "sync_markets",
        "sync_candles",
        "sync_news",
        "calculate_scores",
        "calculate_technical",
        "evaluate_alerts",
    ):
        last_success[job_name] = (
            await session.execute(
                select(func.max(JobRun.started_at)).where(
                    JobRun.job_name == job_name, JobRun.status == "success"
                )
            )
        ).scalar_one_or_none()

    tracked_assets = (
        await session.execute(
            select(func.count()).select_from(Asset).where(Asset.is_active.is_(True))
        )
    ).scalar_one()
    stablecoins = (
        await session.execute(
            select(func.count())
            .select_from(Asset)
            .where(Asset.asset_class == "stablecoin", Asset.is_active.is_(True))
        )
    ).scalar_one()
    candles_loaded = (
        await session.execute(select(func.count()).select_from(Candle))
    ).scalar_one()

    skipped_rows = (
        (
            await session.execute(
                select(AssetProviderMapping).where(
                    AssetProviderMapping.provider == "ccxt_canonical",
                    AssetProviderMapping.exchange.is_(None),
                )
            )
        )
        .scalars()
        .all()
    )
    skip_reasons: dict[str, int] = {}
    for row in skipped_rows:
        reason = (row.meta or {}).get("skip_reason", "unknown")
        skip_reasons[reason] = skip_reasons.get(reason, 0) + 1

    warnings = [
        {"provider": row.provider, "error": row.last_error}
        for row in (
            (
                await session.execute(
                    select(Integration).where(Integration.last_error.is_not(None))
                )
            )
            .scalars()
            .all()
        )
    ]

    return {
        "last_market_sync": last_success["sync_markets"],
        "last_candle_sync": last_success["sync_candles"],
        "last_news_sync": last_success["sync_news"],
        "last_score_calculation": last_success["calculate_scores"],
        "last_technical_calculation": last_success["calculate_technical"],
        "last_alert_evaluation": last_success["evaluate_alerts"],
        "tracked_assets": tracked_assets,
        "stablecoins_excluded_from_setups": stablecoins,
        "candles_loaded": candles_loaded,
        "skipped_pairs": len(skipped_rows),
        "skip_reasons": skip_reasons,
        "provider_warnings": warnings,
    }


async def trigger_job(redis_client: Redis, job_name: str) -> dict[str, Any]:
    task = JOB_TASKS.get(job_name)
    if task is None:
        raise APIError(
            "unknown_job",
            f"Unknown job '{job_name}'. Allowed: {', '.join(sorted(JOB_TASKS))}.",
            400,
        )
    # One manual trigger per job per 30s — protects the queue from
    # accidental double-clicks and spam.
    rate = await increment_and_check(
        redis_client, f"jobtrigger:{job_name}", limit=1, window_seconds=30
    )
    if rate.limited:
        raise APIError(
            "job_recently_triggered",
            "This job was triggered moments ago. Give it a few seconds — "
            "progress appears in the job list below.",
            429,
        )
    celery_app.send_task(task)
    return {"queued": True, "job": job_name, "task": task}
