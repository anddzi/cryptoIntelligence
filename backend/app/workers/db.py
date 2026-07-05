"""Async session context for worker tasks (engine per task run, disposed after)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import create_engine_and_sessionmaker


@asynccontextmanager
async def worker_session() -> AsyncIterator[AsyncSession]:
    engine, sessionmaker = create_engine_and_sessionmaker(get_settings())
    try:
        async with sessionmaker() as session:
            yield session
    finally:
        await engine.dispose()
