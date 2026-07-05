from __future__ import annotations

from httpx import AsyncClient

from app.integrations.registry import PROVIDER_DEFINITIONS


async def test_list_merges_registry_and_state(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.get("/api/integrations", headers=auth_headers)
    assert response.status_code == 200
    rows = {row["provider"]: row for row in response.json()}
    assert set(rows) == set(PROVIDER_DEFINITIONS)

    coingecko = rows["coingecko"]
    assert coingecko["required_for_mvp"] is True
    assert coingecko["enabled"] is True
    # CoinGecko works keyless on the free tier -> key optional
    assert coingecko["status"] == "not_configured"
    assert coingecko["has_key"] is False
    assert coingecko["masked_key"] is None

    # Anthropic requires a key and is enabled by default
    assert rows["anthropic"]["status"] == "missing_key"

    assert rows["gdelt"]["status"] == "disabled"
    assert rows["ccxt"]["status"] == "not_configured"
    assert rows["telegram"]["deferred"] is True


async def test_save_key_single_field(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/coingecko/key",
        headers=auth_headers,
        json={"key": "cg-test-key-12345678"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "saved"
    assert body["masked_key"].endswith("5678")
    assert "cg-test-key" not in body["masked_key"]

    listing = await client.get("/api/integrations", headers=auth_headers)
    row = next(r for r in listing.json() if r["provider"] == "coingecko")
    assert row["has_key"] is True
    assert row["status"] == "not_configured"  # key present, not yet tested
    assert row["masked_key"].endswith("5678")


async def test_save_key_multi_field(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    # Partial fields rejected
    response = await client.post(
        "/api/integrations/x_twitter/key",
        headers=auth_headers,
        json={"values": {"bearer_token": "abc12345"}},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_key_payload"
    assert "api_secret" in response.json()["error"]["details"]["missing_fields"]

    # Full set accepted
    response = await client.post(
        "/api/integrations/x_twitter/key",
        headers=auth_headers,
        json={
            "values": {
                "bearer_token": "bt-123456789",
                "api_key": "ak-123456789",
                "api_secret": "as-123456789",
            }
        },
    )
    assert response.status_code == 200


async def test_save_key_rejected_for_keyless_provider(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/ccxt/key", headers=auth_headers, json={"key": "whatever-123"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "provider_has_no_key"


async def test_delete_key(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    await client.post(
        "/api/integrations/coingecko/key",
        headers=auth_headers,
        json={"key": "cg-test-key-12345678"},
    )
    response = await client.delete(
        "/api/integrations/coingecko/key", headers=auth_headers
    )
    assert response.status_code == 204

    listing = await client.get("/api/integrations", headers=auth_headers)
    row = next(r for r in listing.json() if r["provider"] == "coingecko")
    assert row["has_key"] is False
    assert row["masked_key"] is None
    assert row["status"] == "not_configured"  # key is optional for coingecko


async def test_patch_enable_disable(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.patch(
        "/api/integrations/gdelt", headers=auth_headers, json={"enabled": True}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "not_configured"

    response = await client.patch(
        "/api/integrations/gdelt",
        headers=auth_headers,
        json={"enabled": False, "config": {"rate_limit_per_minute": 30}},
    )
    assert response.json()["status"] == "disabled"


async def test_test_endpoint_missing_key(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/anthropic/test", headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert body["status"] == "missing_key"


async def test_test_endpoint_keyless_provider(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post("/api/integrations/rss/test", headers=auth_headers)
    body = response.json()
    assert body["ok"] is True
    assert "later phase" in body["message"]


async def test_unknown_provider_404(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    response = await client.post(
        "/api/integrations/doesnotexist/test", headers=auth_headers
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "provider_not_found"


async def test_graceful_degradation_all_providers_testable(
    client: AsyncClient,
    auth_headers: dict[str, str],
    monkeypatch: __import__("pytest").MonkeyPatch,
) -> None:
    """No provider may raise with an empty secret store — missing keys must
    propagate as status, never as exceptions. Real coingecko/ccxt adapters
    are replaced with stubs so the test performs no network IO."""
    from app.integrations import factory
    from app.integrations.stubs import StubProvider

    def stub_only(definition, *, has_secret, enabled, secret_values=None):
        return StubProvider(definition, has_secret=has_secret, enabled=enabled)

    monkeypatch.setattr(factory, "build_provider", stub_only)
    for provider in PROVIDER_DEFINITIONS:
        response = await client.post(
            f"/api/integrations/{provider}/test", headers=auth_headers
        )
        assert response.status_code == 200, provider
        assert response.json()["status"] in {
            "connected",
            "missing_key",
            "disabled",
            "error",
            "rate_limited",
            "degraded",
            "not_configured",
        }
