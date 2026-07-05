"""Test fixtures.

Environment variables MUST be set before any ``app.*`` import, because
settings groups read the environment at instantiation.
"""

from __future__ import annotations

import os

from cryptography.fernet import Fernet

TEST_AUTH_TOKEN = "test-token-0123456789abcdefghijklmnopqrstuv"  # 43 chars
TEST_FERNET_KEY = Fernet.generate_key().decode()

os.environ["APP_ENV"] = "development"
os.environ["AUTH_ENABLED"] = "true"
os.environ["AUTH_TOKEN"] = TEST_AUTH_TOKEN
os.environ["ENCRYPT_SECRETS"] = "true"
os.environ["SECRET_ENCRYPTION_KEY"] = TEST_FERNET_KEY
os.environ["LOG_LEVEL"] = "WARNING"

from collections.abc import AsyncIterator  # noqa: E402

import fakeredis.aioredis  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.api.deps import get_db, get_redis  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.redactor import redactor  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_state() -> AsyncIterator[None]:
    """Isolate settings cache and redactor registrations between tests."""
    get_settings.cache_clear()
    redactor.clear_registered()
    yield
    get_settings.cache_clear()
    redactor.clear_registered()


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def sessionmaker_fixture(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
async def session(
    sessionmaker_fixture: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with sessionmaker_fixture() as s:
        yield s


@pytest.fixture
def fake_redis() -> fakeredis.aioredis.FakeRedis:
    return fakeredis.aioredis.FakeRedis()


@pytest.fixture
def app(sessionmaker_fixture: async_sessionmaker[AsyncSession], fake_redis):  # type: ignore[no-untyped-def]
    application = create_app()

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with sessionmaker_fixture() as s:
            yield s

    async def override_get_redis():  # type: ignore[no-untyped-def]
        return fake_redis

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_redis] = override_get_redis
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:  # type: ignore[no-untyped-def]
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TEST_AUTH_TOKEN}"}
