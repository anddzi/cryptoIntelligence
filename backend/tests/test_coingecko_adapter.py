from __future__ import annotations

import httpx

from app.integrations.coingecko import CoinGeckoAdapter

MARKETS_FIXTURE = [
    {
        "id": "bitcoin", "symbol": "btc", "name": "Bitcoin",
        "current_price": 100000.0, "market_cap": 2000000000000,
        "fully_diluted_valuation": 2100000000000, "total_volume": 50000000000,
        "market_cap_rank": 1, "circulating_supply": 19700000,
        "total_supply": 21000000, "max_supply": 21000000,
        "image": "https://img/btc.png", "last_updated": "2026-07-04T10:00:00Z",
        "price_change_percentage_1h_in_currency": 0.5,
        "price_change_percentage_24h_in_currency": 2.1,
        "price_change_percentage_7d_in_currency": -1.3,
    },
]


def _client(handler: httpx.MockTransport) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=handler, base_url="https://api.coingecko.com/api/v3")


async def test_ping_ok_without_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/ping")
        assert "x-cg-demo-api-key" not in request.headers
        return httpx.Response(200, json={"gecko_says": "(V3) To the Moon!"})

    adapter = CoinGeckoAdapter(client=_client(httpx.MockTransport(handler)))
    result = await adapter.test_connection()
    assert result.ok is True
    assert result.status == "connected"
    assert "free tier" in result.message


async def test_ping_sends_key_header() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("x-cg-demo-api-key") == "cg-key-123"
        return httpx.Response(200, json={})

    adapter = CoinGeckoAdapter(api_key="cg-key-123", client=_client(httpx.MockTransport(handler)))
    result = await adapter.test_connection()
    assert result.ok is True


async def test_ping_rate_limited() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate limited"})

    adapter = CoinGeckoAdapter(client=_client(httpx.MockTransport(handler)))
    result = await adapter.test_connection()
    assert result.ok is False
    assert result.status == "rate_limited"


async def test_fetch_markets_params_and_parse() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/coins/markets")
        assert request.url.params["vs_currency"] == "usd"
        assert request.url.params["price_change_percentage"] == "1h,24h,7d"
        return httpx.Response(200, json=MARKETS_FIXTURE)

    adapter = CoinGeckoAdapter(client=_client(httpx.MockTransport(handler)))
    rows = await adapter.fetch_markets(per_page=250, page=1)
    assert rows[0]["id"] == "bitcoin"
