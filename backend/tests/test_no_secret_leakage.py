"""Seeds a known fake key, exercises every endpoint plus a forced exception,
and asserts the key never appears in any response body, header, or emitted
log line."""

from __future__ import annotations

import logging

import pytest
from httpx import AsyncClient, Response

from app.core.logging import JsonFormatter, RedactionFilter

FAKE_SECRET = "sk-ant-test-secret-abcdef1234567890"


def _assert_clean(response: Response) -> None:
    assert FAKE_SECRET not in response.text
    for name, value in response.headers.items():
        assert FAKE_SECRET not in value, name


async def test_secret_never_leaks(
    client: AsyncClient,
    auth_headers: dict[str, str],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.DEBUG)
    caplog.handler.addFilter(RedactionFilter())

    # Stub the provider factory: this test must never perform network IO.
    from app.integrations import factory
    from app.integrations.stubs import StubProvider

    monkeypatch.setattr(
        factory,
        "build_provider",
        lambda definition, *, has_secret, enabled, secret_values=None: StubProvider(
            definition, has_secret=has_secret, enabled=enabled
        ),
    )

    # Save the fake key
    response = await client.post(
        "/api/integrations/anthropic/key",
        headers=auth_headers,
        json={"key": FAKE_SECRET},
    )
    assert response.status_code == 200
    _assert_clean(response)

    # Exercise all endpoints
    for call in (
        client.get("/api/integrations", headers=auth_headers),
        client.post("/api/integrations/anthropic/test", headers=auth_headers),
        client.patch(
            "/api/integrations/anthropic", headers=auth_headers, json={"enabled": True}
        ),
        client.get("/api/health"),
    ):
        _assert_clean(await call)

    # Validation error path: malformed body containing the secret must not be
    # echoed back (details are sanitized).
    response = await client.post(
        "/api/integrations/anthropic/key",
        headers=auth_headers,
        json={"key": {"nested": FAKE_SECRET}},
    )
    assert response.status_code == 422
    _assert_clean(response)

    # Forced unhandled exception carrying the secret in its message.
    from app.services import integration_service

    async def boom(session: object) -> None:
        raise RuntimeError(f"connection failed with token {FAKE_SECRET}")

    monkeypatch.setattr(integration_service, "list_integrations", boom)
    response = await client.get("/api/integrations", headers=auth_headers)
    assert response.status_code == 500
    _assert_clean(response)
    assert response.json()["error"]["code"] == "internal_error"

    # Every captured log record, rendered through the real formatter/filter
    # pipeline, must be clean (the secret was registered with the redactor
    # when it was saved).
    formatter = JsonFormatter()
    for record in caplog.records:
        assert FAKE_SECRET not in formatter.format(record)
