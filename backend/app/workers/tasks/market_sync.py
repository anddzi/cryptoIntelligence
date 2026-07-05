"""Scheduled market-data jobs (Phase 2)."""

from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.integrations.ccxt_public import CCXTPublicAdapter
from app.integrations.coingecko import CoinGeckoAdapter
from app.services import integration_service, market_sync_service
from app.workers.celery_app import celery_app
from app.workers.db import worker_session
from app.workers.decorators import tracked_job


async def _run_sync_markets() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        secrets = await integration_service.get_decrypted_secret(
            session, settings, "coingecko"
        )
        adapter = CoinGeckoAdapter(api_key=(secrets or {}).get("api_key"))
        return await market_sync_service.sync_markets(session, adapter, settings)


@celery_app.task(name="app.workers.tasks.market_sync.sync_markets")
@tracked_job("sync_markets", provider="coingecko")
def sync_markets() -> dict[str, int]:
    return asyncio.run(_run_sync_markets())


async def _run_sync_candles() -> dict[str, int]:
    settings = get_settings()
    async with worker_session() as session:
        return await market_sync_service.sync_candles(
            session, CCXTPublicAdapter(), settings
        )


@celery_app.task(name="app.workers.tasks.market_sync.sync_candles")
@tracked_job("sync_candles", provider="ccxt")
def sync_candles() -> dict[str, int]:
    return asyncio.run(_run_sync_candles())
