from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.services.market_sync_service import sync_markets
from tests.test_coingecko_adapter import MARKETS_FIXTURE
from tests.test_market_sync import ETH_ITEM, FakeCoinGecko

LOWLIQ_ITEM = {
    "id": "lowliq", "symbol": "llq", "name": "LowLiq Token",
    "current_price": 0.01, "market_cap": 50000000,
    "fully_diluted_valuation": 90000000, "total_volume": 200000,  # < $1M
    "market_cap_rank": 480, "circulating_supply": None,
    "total_supply": None, "max_supply": None,
    "image": None, "last_updated": "2026-07-04T10:00:00Z",
    "price_change_percentage_1h_in_currency": 0.1,
    "price_change_percentage_24h_in_currency": 45.0,
    "price_change_percentage_7d_in_currency": 60.0,
}


def _fresh(items: list[dict]) -> list[dict]:
    """Fixture timestamps must be recent, or the staleness flag fires."""
    from datetime import UTC, datetime

    now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return [dict(item, last_updated=now) for item in items]


async def _seed(session: AsyncSession) -> None:
    await sync_markets(
        session,
        FakeCoinGecko(_fresh(list(MARKETS_FIXTURE) + [ETH_ITEM, LOWLIQ_ITEM])),  # type: ignore[arg-type]
        Settings(),
    )


async def test_screener_rows_and_liquidity_flags(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get("/api/market/screener", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    symbols = [row["symbol"] for row in body["rows"]]
    assert symbols[0] == "BTC"  # default sort: market_cap desc

    lowliq = next(row for row in body["rows"] if row["symbol"] == "LLQ")
    assert "low_liquidity" in lowliq["risk_flags"]
    assert "low_volume_mcap_ratio" in lowliq["risk_flags"]
    assert lowliq["status"] is None  # placeholder until Phase 7

    btc = next(row for row in body["rows"] if row["symbol"] == "BTC")
    assert btc["risk_flags"] == []


async def test_screener_filters_and_sort(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get(
        "/api/market/screener",
        headers=auth_headers,
        params={"min_volume": 1_000_000, "sort": "price_change_24h", "order": "desc"},
    )
    body = response.json()
    assert body["total"] == 2  # LLQ filtered out
    assert body["rows"][0]["symbol"] == "BTC"  # +2.1% > ETH -0.8%

    response = await client.get(
        "/api/market/screener", headers=auth_headers, params={"exclude_low_liquidity": True}
    )
    assert response.json()["total"] == 2

    response = await client.get(
        "/api/market/screener", headers=auth_headers, params={"search": "ether"}
    )
    assert response.json()["rows"][0]["symbol"] == "ETH"

    response = await client.get(
        "/api/market/screener", headers=auth_headers, params={"sort": "hack"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_sort"


async def test_market_overview(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get("/api/market/overview", headers=auth_headers)
    body = response.json()
    assert body["assets_tracked"] == 3
    assert body["market_regime"] == "unavailable"  # decision #6 — no shallow proxy
    assert body["btc_dominance"] is not None and body["btc_dominance"] > 50
    assert body["top_gainers"][0]["symbol"] == "LLQ"
    assert body["top_losers"][0]["symbol"] == "ETH"


async def test_assets_endpoints(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get("/api/assets", headers=auth_headers, params={"search": "bit"})
    assert response.json()["rows"][0]["symbol"] == "BTC"

    response = await client.get("/api/assets/btc", headers=auth_headers)
    body = response.json()
    assert body["asset"]["symbol"] == "BTC"
    assert body["ticker"]["price_usd"] == 100000.0
    assert body["market_regime"] == "unavailable"
    assert body["in_watchlist"] is False

    response = await client.get("/api/assets/nope", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "asset_not_found"


async def test_watchlist_crud_and_screener_flag(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.post(
        "/api/watchlist", headers=auth_headers, json={"symbol": "sol"}
    )
    assert response.status_code == 404  # unknown asset propagates

    response = await client.post(
        "/api/watchlist", headers=auth_headers, json={"symbol": "btc", "note": "core"}
    )
    assert response.status_code == 200
    asset_id = response.json()["asset_id"]

    # idempotent add
    response = await client.post(
        "/api/watchlist", headers=auth_headers, json={"symbol": "BTC"}
    )
    assert response.status_code == 200

    response = await client.get("/api/watchlist", headers=auth_headers)
    items = response.json()
    assert len(items) == 1
    assert items[0]["symbol"] == "BTC"
    assert items[0]["price"] == 100000.0

    response = await client.get(
        "/api/market/screener", headers=auth_headers, params={"watchlist_only": True}
    )
    assert response.json()["total"] == 1
    assert response.json()["rows"][0]["in_watchlist"] is True

    response = await client.delete(f"/api/watchlist/{asset_id}", headers=auth_headers)
    assert response.status_code == 204
    response = await client.delete(f"/api/watchlist/{asset_id}", headers=auth_headers)
    assert response.status_code == 404
    response = await client.delete("/api/watchlist/not-a-uuid", headers=auth_headers)
    assert response.status_code == 400


async def test_candles_endpoint(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    from app.core.config import Settings as S
    from app.integrations.ccxt_public import CCXTPublicAdapter
    from app.services.market_sync_service import sync_candles
    from tests.test_candle_sync import OHLCV
    from tests.test_ccxt_adapter import FakeExchange, make_factory

    await _seed(session)
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({"BTC/USDT": {"active": True}}, ohlcv=OHLCV),
            "coinbase": FakeExchange({}),
            "kraken": FakeExchange({}),
        })
    )
    await sync_candles(session, adapter, S(), max_assets=1)

    response = await client.get(
        "/api/candles/btc", headers=auth_headers, params={"timeframe": "4h"}
    )
    body = response.json()
    assert body["symbol"] == "BTC"
    assert body["exchange"] == "binance"
    assert body["pair"] == "BTC/USDT"
    assert len(body["candles"]) == 2
    assert body["candles"][0]["close"] == 105.0  # ascending order

    response = await client.get(
        "/api/candles/btc", headers=auth_headers, params={"timeframe": "5m"}
    )
    assert response.status_code == 422  # 5m intentionally not in MVP (decision #3)
