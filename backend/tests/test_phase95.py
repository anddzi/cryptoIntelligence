"""Phase 9.5 coverage: classification, stablecoin caps, screener filters,
system endpoints, attention aggregator, new alert types, candle-skip logic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.asset import Asset, AssetProviderMapping
from app.models.asset_score import AssetScore
from app.models.job_run import JobRun
from app.models.market_ticker import MarketTicker
from app.services import alert_service, scoring_service, system_service
from app.services.asset_classifier import classify, excluded_from_setups
from app.services.scoring_engine import ScoreInput, combine
from app.services.usage_service import hour_bucket
from tests.test_scores_api import _seed_full

NOW = datetime.now(UTC)


# ---------- Classifier ----------

def test_classifier_rules() -> None:
    assert classify("USDT", "Tether") == "stablecoin"
    assert classify("usdc", "USD Coin") == "stablecoin"
    assert classify("XAUT", "Tether Gold") == "stablecoin"
    assert classify("STETH", "Lido Staked Ether") == "liquid_staking"
    assert classify("XYZ", "Super Staked Thing") == "liquid_staking"
    assert classify("WBTC", "Wrapped Bitcoin") == "wrapped"
    assert classify("ABC", "Wrapped Fantom") == "wrapped"
    assert classify("BNB", "BNB") == "exchange_token"
    assert classify("PEPE", "Pepe") == "memecoin"
    assert classify("BTC", "Bitcoin") == "crypto"
    assert classify(None, None) == "unknown"
    assert excluded_from_setups("stablecoin") is True
    assert excluded_from_setups("crypto") is False


# ---------- Stablecoin scoring cap ----------

def test_stablecoin_never_potential_setup() -> None:
    """A stablecoin with perfect liquidity/technicals is still capped at Watch."""
    result = combine(
        Settings(),
        ScoreInput(
            price_change_24h=0.1,
            volume_24h=80_000_000_000.0,
            market_cap=120_000_000_000.0,
            fdv=120_000_000_000.0,
            circulating_supply=120e9,
            total_supply=120e9,
            market_cap_rank=3,
            volume_data_stale=False,
            has_canonical_source=True,
            asset_class="stablecoin",
            technical_score=85,
        ),
    )
    assert result.status in {"Watch", "High Risk", "Avoid"}
    assert any("stablecoin" in c.lower() for c in result.explanation["caps_applied"])


async def _add_stablecoin(session: AsyncSession) -> Asset:
    usdt = Asset(
        coingecko_id="tether",
        symbol="USDT",
        name="Tether",
        asset_class="stablecoin",
        market_cap=120e9,
        market_cap_rank=3,
        circulating_supply=120e9,
        total_supply=120e9,
    )
    session.add(usdt)
    await session.flush()
    session.add(
        MarketTicker(
            asset_id=usdt.id,
            provider="coingecko",
            price_usd=1.0,
            market_cap=120e9,
            fdv=120e9,
            volume_24h=60e9,
            price_change_24h=0.05,
            volume_market_cap_ratio=0.5,
            volume_data_stale=False,
            source_timestamp=NOW,
        )
    )
    await session.commit()
    return usdt


async def test_top_scores_excludes_stablecoins(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    await _add_stablecoin(session)
    await scoring_service.calculate_all(session, Settings())

    rows = (await client.get("/api/scores/top?limit=50", headers=auth_headers)).json()
    assert all(r["symbol"] != "USDT" for r in rows)

    rows = (
        await client.get(
            "/api/scores/top?limit=50&include_stablecoins=true", headers=auth_headers
        )
    ).json()
    assert any(r["symbol"] == "USDT" for r in rows)

    usdt_score = (await client.get("/api/scores/usdt", headers=auth_headers)).json()
    assert usdt_score["status"] != "Potential Setup"
    assert usdt_score["summary"]["what"]  # deterministic summary present


# ---------- Screener filters & sorts ----------

async def test_screener_filters(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    await _add_stablecoin(session)
    await scoring_service.calculate_all(session, Settings())

    base = (await client.get("/api/market/screener", headers=auth_headers)).json()
    assert base["total"] == 4  # BTC, ETH, LLQ, USDT
    usdt_row = next(r for r in base["rows"] if r["symbol"] == "USDT")
    assert usdt_row["asset_class"] == "stablecoin"

    hidden = (
        await client.get(
            "/api/market/screener?hide_stablecoins=true", headers=auth_headers
        )
    ).json()
    assert hidden["total"] == 3
    assert all(r["symbol"] != "USDT" for r in hidden["rows"])

    major = (
        await client.get(
            "/api/market/screener?major_exchange_only=true", headers=auth_headers
        )
    ).json()
    assert [r["symbol"] for r in major["rows"]] == ["BTC"]  # only BTC has canonical

    llq_status = next(
        r["status"] for r in base["rows"] if r["symbol"] == "LLQ"
    )
    by_status = (
        await client.get(
            "/api/market/screener", headers=auth_headers, params={"status": llq_status}
        )
    ).json()
    assert any(r["symbol"] == "LLQ" for r in by_status["rows"])
    assert all(r["status"] == llq_status for r in by_status["rows"])

    tech = (
        await client.get(
            "/api/market/screener?min_technical_score=1", headers=auth_headers
        )
    ).json()
    assert [r["symbol"] for r in tech["rows"]] == ["BTC"]  # only BTC has candles

    news = (
        await client.get(
            "/api/market/screener?has_recent_news=true", headers=auth_headers
        )
    ).json()
    assert any(r["symbol"] == "ETH" for r in news["rows"])
    eth_row = next(r for r in news["rows"] if r["symbol"] == "ETH")
    assert eth_row["has_recent_news"] is True

    risky = (
        await client.get(
            "/api/market/screener?min_risk_score=80", headers=auth_headers
        )
    ).json()
    assert any(r["symbol"] == "LLQ" for r in risky["rows"])

    assert (
        await client.get(
            "/api/market/screener?status=Nope", headers=auth_headers
        )
    ).status_code == 400
    assert (
        await client.get(
            "/api/market/screener?trend=upwards", headers=auth_headers
        )
    ).status_code == 400


async def test_screener_score_sorting(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    rows = (
        await client.get(
            "/api/market/screener?sort=overall_score&order=desc", headers=auth_headers
        )
    ).json()["rows"]
    scores = [r["overall_score"] for r in rows if r["overall_score"] is not None]
    assert scores == sorted(scores, reverse=True)
    assert rows[0]["symbol"] == "BTC"

    rows = (
        await client.get(
            "/api/market/screener?sort=risk_score&order=desc", headers=auth_headers
        )
    ).json()["rows"]
    assert rows[0]["symbol"] == "LLQ"  # riskiest first


# ---------- System endpoints ----------

async def test_system_jobs_and_data_status(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    session.add(
        JobRun(
            job_name="sync_markets",
            status="success",
            started_at=NOW - timedelta(minutes=5),
            finished_at=NOW - timedelta(minutes=4),
            duration_ms=60_000,
            provider="coingecko",
            records_processed=3,
        )
    )
    session.add(
        JobRun(
            job_name="sync_candles",
            status="error",
            started_at=NOW - timedelta(minutes=3),
            error_message="boom",
        )
    )
    await session.commit()

    jobs = (await client.get("/api/system/jobs", headers=auth_headers)).json()
    assert jobs[0]["job_name"] == "sync_candles"
    assert jobs[0]["status"] == "error"
    assert jobs[1]["label"] == "Market data sync"

    status = (await client.get("/api/system/data-status", headers=auth_headers)).json()
    assert status["tracked_assets"] == 3
    assert status["candles_loaded"] > 0
    assert status["last_market_sync"] is not None
    assert "skip_reasons" in status


async def test_system_job_trigger_and_guard(
    client: AsyncClient,
    auth_headers: dict[str, str],
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[str] = []
    monkeypatch.setattr(
        system_service.celery_app, "send_task", lambda name: sent.append(name)
    )

    response = await client.post(
        "/api/system/jobs/market_sync/run", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["queued"] is True
    assert sent == ["app.workers.tasks.market_sync.sync_markets"]

    # Immediate retrigger is guarded
    response = await client.post(
        "/api/system/jobs/market_sync/run", headers=auth_headers
    )
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "job_recently_triggered"
    assert len(sent) == 1

    # Unknown job is rejected — nothing outside the whitelist can be enqueued
    response = await client.post("/api/system/jobs/rm_rf/run", headers=auth_headers)
    assert response.status_code == 400


# ---------- Attention aggregator ----------

async def test_attention_endpoint(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    body = (await client.get("/api/dashboard/attention", headers=auth_headers)).json()
    assert {
        "top_liquid_movers",
        "high_risk_pumps",
        "improving_technical",
        "high_impact_news",
        "watchlist_changes",
        "recent_alerts",
    } <= set(body)
    assert any(p["symbol"] == "LLQ" for p in body["high_risk_pumps"])
    # LLQ volume is below the liquidity minimum -> not a "liquid" mover
    assert all(m["symbol"] != "LLQ" for m in body["top_liquid_movers"])
    assert len(body["high_impact_news"]) >= 1


# ---------- New alert types ----------

async def _force_status_change(session: AsyncSession, symbol: str) -> None:
    asset = (
        await session.execute(select(Asset).where(Asset.symbol == symbol))
    ).scalar_one()
    bucket = hour_bucket()
    previous = (
        await session.execute(
            select(AssetScore)
            .where(AssetScore.asset_id == asset.id)
            .order_by(AssetScore.timestamp.desc())
        )
    ).scalars().first()
    session.add(
        AssetScore(
            asset_id=asset.id,
            timestamp=bucket - timedelta(hours=1),
            status="Watch" if previous.status != "Watch" else "Avoid",
            overall_score=40,
        )
    )
    await session.commit()


async def test_status_change_alert(session: AsyncSession) -> None:
    await _seed_full(session)
    await _force_status_change(session, "BTC")
    await alert_service.create_alert(
        session,
        alert_type="status_change",
        symbol="btc",
        condition={"statuses": [], "watchlist_only": False},
        cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] == 1
    events = await alert_service.list_events(session)
    assert "status changed" in events[0].title
    assert "→" in events[0].title


async def test_technical_threshold_alert(session: AsyncSession) -> None:
    await _seed_full(session)
    await alert_service.create_alert(
        session,
        alert_type="technical_threshold",
        symbol="btc",
        condition={"min_technical_score": 1, "timeframe": "4h"},
        cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] == 1


async def test_liquidity_risk_alert(session: AsyncSession) -> None:
    await _seed_full(session)
    await alert_service.create_alert(
        session,
        alert_type="liquidity_risk",
        symbol="llq",
        condition=None,
        cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] == 1
    events = await alert_service.list_events(session)
    assert events[0].severity == "warning"
    assert "liquidity" in events[0].message.lower()


# ---------- Candle sync skips ----------

async def test_candle_sync_skips_stablecoins_and_invalid_pairs(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.test_market_api import _seed

    await _seed(session)
    await _add_stablecoin(session)

    btc = (
        await session.execute(select(Asset).where(Asset.symbol == "BTC"))
    ).scalar_one()
    # Simulate a previously-resolved pair that is no longer listed
    session.add(
        AssetProviderMapping(
            asset_id=btc.id,
            provider="ccxt_canonical",
            provider_asset_id="BTC",
            provider_symbol="BTC/USDT",
            exchange="binance",
        )
    )
    await session.commit()

    class FakeAdapter:
        def __init__(self) -> None:
            self.preloaded = False

        async def preload_markets(self, exchange_ids=None):
            self.preloaded = True
            return {"binance": 0, "coinbase": 0, "kraken": 0}

        def pair_available(self, exchange_id: str, pair: str) -> bool:
            return False  # everything delisted

        async def resolve_canonical_pair(self, symbol: str):
            return None

        async def fetch_ohlcv(self, *args, **kwargs):  # pragma: no cover
            raise AssertionError("fetch must never run for unavailable pairs")

    from app.services import market_sync_service

    adapter = FakeAdapter()
    result = await market_sync_service.sync_candles(session, adapter, Settings())
    assert adapter.preloaded is True
    assert result["stablecoins_skipped"] == 1  # USDT never reaches resolution
    assert result["invalid_pairs"] == 1  # BTC pair invalidated without fetching
    assert result["candles_written"] == 0

    mapping = (
        await session.execute(
            select(AssetProviderMapping).where(
                AssetProviderMapping.asset_id == btc.id
            )
        )
    ).scalar_one()
    assert mapping.exchange is None
    assert mapping.meta["skip_reason"] == "pair_no_longer_listed"
    assert "binance:BTC/USDT" in mapping.meta["previous_pair"]
