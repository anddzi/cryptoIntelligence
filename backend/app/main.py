"""FastAPI application factory."""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    ai,
    alerts,
    assets,
    backtests,
    candles,
    dashboard,
    global_intel,
    health,
    integrations,
    market,
    news,
    quant,
    scores,
    social,
    system,
    technical,
    watchlist,
)
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, request_id_var
from app.db.session import create_engine_and_sessionmaker

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    for warning in settings.startup_warnings:
        logger.warning(warning)

    engine, sessionmaker = create_engine_and_sessionmaker(settings)
    app.state.engine = engine
    app.state.sessionmaker = sessionmaker
    app.state.redis = aioredis.from_url(settings.redis.redis_url)
    logger.info("Backend started (env=%s)", settings.app.app_env)
    try:
        yield
    finally:
        await app.state.redis.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.app.log_level)

    app = FastAPI(
        title=settings.app.app_name,
        version=settings.app.app_version,
        lifespan=lifespan,
    )

    @app.middleware("http")
    async def request_id_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.app.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(integrations.router)
    app.include_router(assets.router)
    app.include_router(market.router)
    app.include_router(candles.router)
    app.include_router(technical.router)
    app.include_router(news.router)
    app.include_router(scores.router)
    app.include_router(ai.router)
    app.include_router(alerts.router)
    app.include_router(dashboard.router)
    app.include_router(global_intel.router)
    app.include_router(quant.router)
    app.include_router(backtests.router)
    app.include_router(social.router)
    app.include_router(system.router)
    app.include_router(watchlist.router)
    return app


app = create_app()
