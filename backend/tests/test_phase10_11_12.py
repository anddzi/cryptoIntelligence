"""Phases 10-12: market regime, social pipeline, quant math, signal
history with look-ahead safety, validation stats, backtest runner."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.x_adapter import SocialPostDTO
from app.models.asset import Asset
from app.models.backtesting import SignalHistory
from app.models.technical import TechnicalIndicator
from app.services import (
    backtest_service,
    quant_service,
    regime_service,
    scoring_service,
    social_service,
)
from app.services.market_sync_service import upsert_candles
from app.services.social_service import classify_post, virality_score
from tests.test_market_api import _seed
from tests.test_scores_api import _seed_full

NOW = datetime.now(UTC)


# ---------------- Phase 10: regime ----------------

async def test_regime_with_data(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)  # BTC has bullish technicals
    snapshot = await regime_service.compute_regime(session, Settings())
    assert snapshot.regime in regime_service.REGIMES + ("neutral",)
    assert 30 <= (snapshot.confidence_score or 0) <= 85
    assert snapshot.crypto_trend_score is not None  # BTC tech exists
    assert any("BTC" in line for line in snapshot.explanation)
    # macro data absent -> named as missing, confidence not maxed
    assert any("macro" in m for m in snapshot.meta["missing"])

    body = (await client.get("/api/global/regime", headers=auth_headers)).json()
    assert body["regime"] == snapshot.regime
    assert body["missing_inputs"]

    overview = (await client.get("/api/market/overview", headers=auth_headers)).json()
    assert overview["market_regime"] == snapshot.regime  # no longer "unavailable"


async def test_regime_without_data_is_neutral(session: AsyncSession) -> None:
    snapshot = await regime_service.compute_regime(session, Settings())
    assert snapshot.regime == "neutral"
    assert (snapshot.confidence_score or 0) <= 50
    assert snapshot.crypto_trend_score is None


# ---------------- Phase 10: social ----------------

def test_post_classification_authority_rules() -> None:
    # An influencer cannot produce an "official announcement"
    cls, _ = classify_post("We announce a new listing!", "influencer")
    assert cls == "narrative_mention"
    cls, _ = classify_post("Announcing our new listing", "exchange")
    assert cls == "official_announcement"
    cls, _ = classify_post("SEC files enforcement charges", "journalist")
    assert cls == "regulatory_statement"
    cls, rumor = classify_post("Reportedly a big fund is buying", "influencer")
    assert rumor is True
    assert virality_score({"likes": 5000, "retweets": 3000}) >= 80
    assert virality_score({"likes": 10}) <= 40


def _post(pid: str, handle: str, group: str, authority: int, text: str) -> SocialPostDTO:
    return SocialPostDTO(
        external_id=pid, handle=handle, account_name=handle, group=group,
        authority=authority, text=text, url=f"https://x.com/{handle}/status/{pid}",
        posted_at=NOW, metrics={"likes": 100, "retweets": 20},
    )


async def test_social_ingest_and_narratives(session: AsyncSession) -> None:
    await _seed(session)
    posts = [
        _post(
            "1", "coinbase", "exchange", 92,
            "Coinbase announces Ethereum staking upgrade support",
        ),
        _post(
            "2", "WuBlockchain", "journalist", 70,
            "Ethereum staking upgrade support coming to Coinbase",
        ),
        _post("3", "randomguy", "influencer", 45, "Reportedly whales accumulating $BTC — rumor"),
        _post("1", "coinbase", "exchange", 92, "duplicate id"),  # dedup
    ]
    result = await social_service.ingest_posts(session, posts)
    assert result["posts_stored"] == 3
    assert result["duplicates"] == 1

    narratives = await social_service.narratives(session)
    assert len(narratives) == 2
    eth_narrative = next(n for n in narratives if "ETH" in n["affected_assets"])
    assert eth_narrative["posts_count"] == 2
    assert eth_narrative["is_confirmed"] is True  # exchange group participated
    btc_narrative = next(n for n in narratives if "BTC" in n["affected_assets"])
    assert btc_narrative["is_rumor_only"] is True
    assert btc_narrative["is_confirmed"] is False


# ---------------- Phase 11: quant ----------------

async def _seed_daily(session: AsyncSession, asset_id, closes: list[float]) -> None:
    start = NOW - timedelta(days=len(closes))
    rows = [
        {
            "asset_id": asset_id, "exchange": "binance", "timeframe": "1d",
            "timestamp": start + timedelta(days=index),
            "open": close, "high": close * 1.02, "low": close * 0.98,
            "close": close, "volume": 1000.0,
        }
        for index, close in enumerate(closes)
    ]
    await upsert_candles(session, rows)
    await session.commit()


async def test_quant_engine_math(session: AsyncSession) -> None:
    await _seed(session)
    ids = {
        symbol: (
            await session.execute(select(Asset).where(Asset.symbol == symbol))
        ).scalar_one().id
        for symbol in ("BTC", "ETH", "LLQ")
    }
    # BTC +10% over 31d; ETH +40% (stronger); LLQ -30%
    await _seed_daily(session, ids["BTC"], [100 * (1.003 ** i) for i in range(31)])
    await _seed_daily(session, ids["ETH"], [100 * (1.011 ** i) for i in range(31)])
    await _seed_daily(session, ids["LLQ"], [100 * (0.989 ** i) for i in range(31)])
    # ETH indicator: extended + overbought
    session.add(
        TechnicalIndicator(
            asset_id=ids["ETH"], timeframe="4h", timestamp=NOW,
            ema_20=100.0, rsi_14=88.0, volume_spike_ratio=1.0,
        )
    )
    await session.commit()

    result = await quant_service.calculate_all(session, Settings())
    assert result["computed"] == 3
    quant = await quant_service.latest_quant_map(session)

    eth = quant[ids["ETH"]]
    btc = quant[ids["BTC"]]
    llq = quant[ids["LLQ"]]
    # Momentum ranking: ETH > BTC > LLQ
    assert eth.market_rank == 1
    assert llq.market_rank == 3
    assert eth.momentum_score > btc.momentum_score > llq.momentum_score
    # Relative strength vs BTC
    assert float(eth.relative_strength_btc) > 0
    assert float(llq.relative_strength_btc) < 0
    assert btc.relative_strength_btc is None  # BTC vs itself
    # Correlation/beta computed on synthetic co-moving series
    assert eth.correlation_btc is not None
    assert eth.beta_btc is not None
    # ETH: price ~139 vs ema20=100 -> heavily extended + RSI 88
    assert eth.overextension_score >= 80
    # LLQ pumps +45% (ticker) with no news -> anomaly
    assert llq.anomaly_type == "price_up_without_news"
    assert any("Anomaly" in line for line in llq.explanation)


async def test_quant_and_macro_in_combined_score(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    ids = {
        symbol: (
            await session.execute(select(Asset).where(Asset.symbol == symbol))
        ).scalar_one().id
        for symbol in ("BTC", "ETH")
    }
    await _seed_daily(session, ids["BTC"], [100 * (1.003 ** i) for i in range(31)])
    await _seed_daily(session, ids["ETH"], [100 * (1.011 ** i) for i in range(31)])
    await quant_service.calculate_all(session, Settings())
    await regime_service.compute_regime(session, Settings())
    await scoring_service.calculate_all(session, Settings())

    body = (await client.get("/api/scores/btc", headers=auth_headers)).json()
    assert "quant" in body["components_included"]
    assert "macro" in body["components_included"]
    assert body["quant_score"] is not None
    assert body["macro_score"] is not None
    weights = body["explanation"]["weights_used"]
    assert "quant" in weights and "macro" in weights


async def test_quant_endpoints(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    ids = {
        symbol: (
            await session.execute(select(Asset).where(Asset.symbol == symbol))
        ).scalar_one().id
        for symbol in ("BTC", "ETH")
    }
    await _seed_daily(session, ids["BTC"], [100 * (1.003 ** i) for i in range(31)])
    await _seed_daily(session, ids["ETH"], [100 * (1.011 ** i) for i in range(31)])
    await quant_service.calculate_all(session, Settings())

    body = (await client.get("/api/quant/eth", headers=auth_headers)).json()
    assert body["market_rank"] == 1
    assert "Experimental" in body["validation_note"]

    overview = (await client.get("/api/quant/overview", headers=auth_headers)).json()
    assert overview["relative_strength_leaders"][0]["symbol"] == "ETH"

    assert (
        await client.get("/api/quant/llq", headers=auth_headers)
    ).status_code == 404  # no daily candles


# ---------------- Phase 12: signals & backtesting ----------------

async def test_signals_recorded_on_transitions(session: AsyncSession) -> None:
    await _seed_full(session)  # calculate_all ran once inside
    first = (await session.execute(select(SignalHistory))).scalars().all()
    assert len(first) >= 3  # initial statuses are transitions from None
    types = {s.signal_type for s in first}
    assert any(t.startswith("status:") for t in types)
    assert all("overall_score" in (s.features or {}) for s in first)

    # Re-running within the same hour with unchanged statuses adds nothing
    await scoring_service.calculate_all(session, Settings())
    second = (await session.execute(select(SignalHistory))).scalars().all()
    assert len(second) == len(first)


async def test_future_returns_no_lookahead(session: AsyncSession) -> None:
    await _seed(session)
    btc = (
        await session.execute(select(Asset).where(Asset.symbol == "BTC"))
    ).scalar_one()
    signal_time = NOW - timedelta(hours=30)  # 4h & 24h elapsed, 7d NOT
    session.add(
        SignalHistory(
            asset_id=btc.id,
            signal_type="status:Potential Setup",
            signal_time=signal_time,
            entry_price=100.0,
            features={"regime": "risk_on", "overall_score": 75},
        )
    )
    rows = [
        {
            "asset_id": btc.id, "exchange": "binance", "timeframe": "1h",
            "timestamp": signal_time + timedelta(hours=4),
            "open": 110, "high": 111, "low": 109, "close": 110.0, "volume": 10,
        },
        {
            "asset_id": btc.id, "exchange": "binance", "timeframe": "1h",
            "timestamp": signal_time + timedelta(hours=24),
            "open": 90, "high": 91, "low": 89, "close": 90.0, "volume": 10,
        },
    ]
    await upsert_candles(session, rows)
    await session.commit()

    result = await backtest_service.update_future_returns(session)
    assert result["returns_filled"] == 2

    signal = (await session.execute(select(SignalHistory))).scalar_one()
    assert float(signal.future_return_4h) == 10.0
    assert float(signal.future_return_24h) == -10.0
    assert signal.future_return_7d is None  # window not elapsed — NEVER early

    # Idempotent second run
    again = await backtest_service.update_future_returns(session)
    assert again["returns_filled"] == 0


async def test_validation_and_backtest_run(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed(session)
    btc = (
        await session.execute(select(Asset).where(Asset.symbol == "BTC"))
    ).scalar_one()
    for index, ret in enumerate([5.0, -2.0, 8.0, 1.0]):
        session.add(
            SignalHistory(
                asset_id=btc.id,
                signal_type="status:Potential Setup",
                signal_time=NOW - timedelta(days=index + 1),
                entry_price=100.0,
                future_return_4h=ret / 2,
                future_return_24h=ret,
                features={"regime": "risk_on", "overall_score": 70 + index},
            )
        )
    await session.commit()

    stats = (await client.get("/api/backtests/validation", headers=auth_headers)).json()
    entry = next(s for s in stats if s["signal_type"] == "status:Potential Setup")
    assert entry["samples"] == 4
    assert entry["24h"]["win_rate"] == 75.0
    assert entry["false_positive_rate"] == 25.0
    assert entry["verdict"] == "insufficient_data"  # < 20 samples: honest
    assert entry["by_regime_24h"]["risk_on"]["samples"] == 4

    response = await client.post(
        "/api/backtests/runs",
        headers=auth_headers,
        json={
            "name": "Setups with score >= 72",
            "strategy": {"status": "Potential Setup", "min_overall_score": 72},
            "period_days": 30,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["metrics"]["signals_considered"] == 4
    assert body["metrics"]["signals_matched"] == 2  # scores 72, 73 pass
    assert "not a promise" in body["metrics"]["note"]

    runs = (await client.get("/api/backtests/runs", headers=auth_headers)).json()
    assert runs[0]["run_id"] == body["run_id"]

    assert (
        await client.post(
            "/api/backtests/runs", headers=auth_headers,
            json={"name": "bad", "strategy": {}},
        )
    ).status_code == 400
