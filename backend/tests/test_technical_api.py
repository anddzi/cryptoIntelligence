from __future__ import annotations

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import technical_service
from tests.test_market_api import _seed


async def _seed_candles(
    session: AsyncSession, asset_id, timeframe: str = "4h", n: int = 220
) -> None:
    from app.services.market_sync_service import upsert_candles

    start = datetime(2026, 6, 1, tzinfo=UTC)
    step = timedelta(hours=4)
    rows = []
    for i in range(n):
        price = 100.0 * (1.004**i)
        rows.append(
            {
                "asset_id": asset_id,
                "exchange": "binance",
                "timeframe": timeframe,
                "timestamp": start + step * i,
                "open": price,
                "high": price * 1.01,
                "low": price * 0.99,
                "close": price,
                "volume": 1000.0 + i,
                "pair": "BTC/USDT",
                "source": "ccxt",
            }
        )
    await upsert_candles(session, rows)
    await session.commit()


async def _btc_id(session: AsyncSession):
    from sqlalchemy import select

    from app.models.asset import Asset

    return (
        await session.execute(select(Asset).where(Asset.symbol == "BTC"))
    ).scalar_one().id


async def test_technical_endpoint_computes_on_demand(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    await _seed_candles(session, await _btc_id(session))

    response = await client.get(
        "/api/technical/btc", headers=auth_headers, params={"timeframe": "4h"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "BTC"
    assert 0 <= body["technical_score"] <= 100
    assert body["trend"] == "bullish"
    assert body["explanation"]
    assert body["indicators"]["ema_20"] is not None
    assert body["support_levels"] and body["resistance_levels"]


async def test_technical_worker_persists_and_screener_joins(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    await _seed_candles(session, await _btc_id(session))

    result = await technical_service.calculate_all(session)
    assert result["computed"] == 1

    # Second run upserts the same (asset, tf, timestamp) — no growth
    result2 = await technical_service.calculate_all(session)
    assert result2["computed"] == 1

    response = await client.get("/api/market/screener", headers=auth_headers)
    btc = next(r for r in response.json()["rows"] if r["symbol"] == "BTC")
    assert btc["technical_score"] is not None
    eth = next(r for r in response.json()["rows"] if r["symbol"] == "ETH")
    assert eth["technical_score"] is None  # no candles -> honestly null


async def test_technical_no_candles_404(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get("/api/technical/eth", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "technical_unavailable"


async def test_technical_bad_timeframe_rejected(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    response = await client.get(
        "/api/technical/btc", headers=auth_headers, params={"timeframe": "5m"}
    )
    assert response.status_code == 422
