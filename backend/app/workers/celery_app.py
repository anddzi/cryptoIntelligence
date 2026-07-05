"""Celery application + Beat schedule.

Phase 1 ships a single no-op heartbeat task proving the worker/beat/job_runs
pipeline end to end. Real jobs arrive with their phases.
"""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "crypto_intelligence_terminal",
    broker=settings.redis.redis_url,
    include=[
        "app.workers.tasks.heartbeat",
        "app.workers.tasks.market_sync",
        "app.workers.tasks.technical",
        "app.workers.tasks.news_scoring",
        "app.workers.tasks.alerts",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "heartbeat": {
            "task": "app.workers.tasks.heartbeat.heartbeat",
            "schedule": float(settings.workers.heartbeat_interval_seconds),
        },
        "sync_markets": {
            "task": "app.workers.tasks.market_sync.sync_markets",
            "schedule": float(settings.universe.market_sync_interval_minutes * 60),
        },
        "sync_candles": {
            "task": "app.workers.tasks.market_sync.sync_candles",
            "schedule": float(settings.universe.candle_sync_interval_minutes * 60),
        },
        "calculate_technical": {
            "task": "app.workers.tasks.technical.calculate_technical",
            "schedule": float(settings.universe.score_recalc_interval_minutes * 60),
        },
        "sync_news": {
            "task": "app.workers.tasks.news_scoring.sync_news",
            "schedule": float(settings.universe.news_sync_interval_minutes * 60),
        },
        "calculate_scores": {
            "task": "app.workers.tasks.news_scoring.calculate_scores",
            "schedule": float(settings.universe.score_recalc_interval_minutes * 60),
        },
        "evaluate_alerts": {
            "task": "app.workers.tasks.alerts.evaluate_alerts",
            "schedule": float(settings.universe.alert_eval_interval_minutes * 60),
        },
    },
)
