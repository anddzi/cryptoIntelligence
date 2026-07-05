from __future__ import annotations

import pytest
from httpx import AsyncClient

REQUIRED_KEYS = {"code", "message", "details", "request_id"}


async def test_api_error_envelope(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/nope/test", headers=auth_headers
    )
    assert response.status_code == 404
    error = response.json()["error"]
    assert set(error) == REQUIRED_KEYS
    assert error["code"] == "provider_not_found"
    assert error["request_id"] == response.headers["X-Request-ID"]


async def test_validation_error_envelope_sanitized(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/coingecko/key", headers=auth_headers, json={"key": ""}
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    for detail in error["details"]:
        assert set(detail) <= {"loc", "msg", "type"}
        assert "input" not in detail
        assert "ctx" not in detail


async def test_unhandled_exception_envelope(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import integration_service

    async def boom(session: object) -> None:
        raise RuntimeError("kaboom with sensitive traceback")

    monkeypatch.setattr(integration_service, "list_integrations", boom)
    response = await client.get("/api/integrations", headers=auth_headers)
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert "kaboom" not in response.text  # no exception detail to the client
    assert error["request_id"] is not None
