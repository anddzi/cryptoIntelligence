from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from tests.conftest import TEST_AUTH_TOKEN


async def test_missing_token_rejected(client: AsyncClient) -> None:
    response = await client.get("/api/integrations")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_wrong_token_rejected(client: AsyncClient) -> None:
    response = await client.get(
        "/api/integrations", headers={"Authorization": "Bearer wrong-token"}
    )
    assert response.status_code == 401


async def test_wrong_scheme_rejected(client: AsyncClient) -> None:
    response = await client.get(
        "/api/integrations", headers={"Authorization": f"Basic {TEST_AUTH_TOKEN}"}
    )
    assert response.status_code == 401


async def test_valid_token_accepted(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.get("/api/integrations", headers=auth_headers)
    assert response.status_code == 200


async def test_health_is_unauthenticated(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.status_code == 200


async def test_auth_disable_works_in_development(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    get_settings.cache_clear()
    response = await client.get("/api/integrations")
    assert response.status_code == 200


async def test_auth_disable_ignored_in_production(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    get_settings.cache_clear()
    response = await client.get("/api/integrations")
    assert response.status_code == 401
