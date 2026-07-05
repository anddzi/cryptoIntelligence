from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.asset import AssetProviderMapping
from app.services import news_service, scoring_service, technical_service
from tests.test_market_api import _seed
from tests.test_news_pipeline import ARTICLES
from tests.test_technical_api import _btc_id, _seed_candles


async def _seed_full(session: AsyncSession) -> None:
    await _seed(session)
    btc_id = await _btc_id(session)
    session.add(
        AssetProviderMapping(
            asset_id=btc_id,
            provider="ccxt_canonical",
            provider_asset_id="BTC",
            provider_symbol="BTC/USDT",
            exchange="binance",
        )
    )
    await session.commit()
    await _seed_candles(session, btc_id)
    await technical_service.calculate_all(session)
    await news_service.ingest_articles(session, ARTICLES)
    await scoring_service.calculate_all(session, Settings())


async def test_score_breakdown_endpoint(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    response = await client.get("/api/scores/btc", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "BTC"
    assert body["status"] in {"Potential Setup", "Needs Confirmation", "Watch"}
    assert {"technical", "fundamental", "liquidity"} <= set(body["components_included"])
    assert "Experimental" in body["explanation"]["validation_note"]
    assert body["liquidity_score"] >= 60
    if body["status"] == "Potential Setup":
        assert "Experimental" in body["main_reason"]
        assert body["required_confirmation"]


async def test_low_liquidity_pump_capped(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    response = await client.get("/api/scores/llq", headers=auth_headers)
    body = response.json()
    assert body["status"] in {"High Risk", "Avoid"}
    assert "high_risk_pump" in body["risk_flags"]
    assert any("Rule 2" in c for c in body["explanation"]["caps_applied"])
    # a 45% pump with $200k volume must NEVER look like a setup
    assert body["status"] not in {"Potential Setup", "Needs Confirmation", "Watch"}


async def test_renormalization_no_technical(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    response = await client.get("/api/scores/eth", headers=auth_headers)
    body = response.json()
    assert "technical" not in body["components_included"]  # no ETH candles
    assert "news" in body["components_included"]  # upgrade event linked
    assert body["news_score"] is not None


async def test_top_scores_endpoint(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    response = await client.get("/api/scores/top", headers=auth_headers)
    rows = response.json()
    assert rows[0]["symbol"] == "BTC"  # ranked by overall desc
    scores = [r["overall_score"] for r in rows]
    assert scores == sorted(scores, reverse=True)

    llq_status = (
        await client.get("/api/scores/llq", headers=auth_headers)
    ).json()["status"]
    assert llq_status in {"High Risk", "Avoid"}
    response = await client.get(
        "/api/scores/top", headers=auth_headers, params={"status": llq_status}
    )
    assert all(r["status"] == llq_status for r in response.json())
    assert any(r["symbol"] == "LLQ" for r in response.json())


async def test_screener_and_detail_show_status(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    response = await client.get("/api/market/screener", headers=auth_headers)
    btc = next(r for r in response.json()["rows"] if r["symbol"] == "BTC")
    assert btc["overall_score"] is not None
    assert btc["status"] is not None
    llq = next(r for r in response.json()["rows"] if r["symbol"] == "LLQ")
    assert llq["status"] in {"High Risk", "Avoid"}

    response = await client.get("/api/assets/btc", headers=auth_headers)
    body = response.json()
    assert body["status"] is not None
    assert body["main_reason"] is not None


async def test_score_unavailable_and_unknown(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)  # tickers but no scoring run
    response = await client.get("/api/scores/btc", headers=auth_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "score_unavailable"
    response = await client.get("/api/scores/nope", headers=auth_headers)
    assert response.status_code == 404
