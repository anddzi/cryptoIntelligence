from __future__ import annotations

from collections.abc import AsyncIterator

from httpx import ASGITransport, AsyncClient

from app.api.deps import get_db, get_redis


async def test_health_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["redis"] == "ok"
    assert body["version"] == "0.1.0"
    # Minimal surface only — no provider names, no counts.
    assert set(body) == {"status", "database", "redis", "version"}


class _BrokenSession:
    async def execute(self, *args: object, **kwargs: object) -> None:
        raise RuntimeError("db down")


class _BrokenRedis:
    async def ping(self) -> None:
        raise RuntimeError("redis down")


async def test_health_degraded_database(app) -> None:  # type: ignore[no-untyped-def]
    async def broken_db() -> AsyncIterator[_BrokenSession]:
        yield _BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "error"
    assert body["redis"] == "ok"


async def test_health_degraded_redis(app) -> None:  # type: ignore[no-untyped-def]
    async def broken_redis() -> _BrokenRedis:
        return _BrokenRedis()

    app.dependency_overrides[get_redis] = broken_redis
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")
    body = response.json()
    assert body["status"] == "degraded"
    assert body["redis"] == "error"
