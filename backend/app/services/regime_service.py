"""Market Regime engine (Phase 10).

Deterministic and honest about missing data: without macro providers the
regime is computed from crypto-internal signals only (BTC/ETH trend,
market breadth, volatility) at reduced confidence. It never guesses from
data it does not have — every input that is missing lowers confidence and
is named in the explanation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.asset import Asset
from app.models.global_intel import MacroEvent, MarketRegimeSnapshot
from app.models.technical import TechnicalScore
from app.services.usage_service import hour_bucket

REGIMES = ("risk_on", "neutral", "risk_off", "panic", "euphoric", "event_risk")

# Macro alignment for the Scoring Engine (10_SCORING §2.5): does the global
# context support taking crypto risk?
REGIME_ALIGNMENT: dict[str, int] = {
    "risk_on": 75,
    "euphoric": 55,   # supportive but crowded
    "neutral": 55,
    "event_risk": 40,
    "risk_off": 30,
    "panic": 15,
}


async def _latest_tech(session: AsyncSession, symbol: str) -> TechnicalScore | None:
    return (
        await session.execute(
            select(TechnicalScore)
            .join(Asset, Asset.id == TechnicalScore.asset_id)
            .where(Asset.symbol == symbol, TechnicalScore.timeframe == "4h")
            .order_by(TechnicalScore.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def compute_regime(session: AsyncSession, settings: Settings) -> MarketRegimeSnapshot:
    from app.services.attention_service import _latest_tickers_with_assets

    now = datetime.now(UTC)
    explanation: list[str] = []
    missing: list[str] = []

    btc = await _latest_tech(session, "BTC")
    eth = await _latest_tech(session, "ETH")

    # --- crypto trend (BTC 60% / ETH 40% of the component) ---
    trend_points = 0.0
    trend_weight = 0.0
    for row, weight, name in ((btc, 0.6, "BTC"), (eth, 0.4, "ETH")):
        if row is None or row.technical_score is None:
            missing.append(f"{name} technical data")
            continue
        trend_points += weight * row.technical_score
        trend_weight += weight
        explanation.append(
            f"{name} 4h trend is {row.trend_state or 'unknown'} "
            f"(technical score {row.technical_score})."
        )
    crypto_trend = round(trend_points / trend_weight) if trend_weight else None

    # --- breadth & volatility from liquid tickers ---
    tickers = await _latest_tickers_with_assets(session)
    min_volume = settings.liquidity.min_volume_24h_usd
    changes = [
        float(t.price_change_24h)
        for a, t in tickers
        if t.price_change_24h is not None
        and t.volume_24h is not None
        and float(t.volume_24h) >= min_volume
        and a.asset_class != "stablecoin"
    ]
    breadth = volatility = None
    median_change = 0.0
    if len(changes) >= 3:
        up_share = sum(1 for c in changes if c > 0) / len(changes)
        breadth = round(up_share * 100)
        median_change = median(changes)
        median_abs = median(abs(c) for c in changes)
        volatility = min(100, round(median_abs * 8))
        explanation.append(
            f"Breadth: {breadth}% of {len(changes)} liquid assets are up over 24h "
            f"(median move {median_change:+.1f}%)."
        )
    else:
        missing.append("enough liquid assets for breadth")

    # --- macro event risk (only if macro data exists) ---
    upcoming = (
        (
            await session.execute(
                select(MacroEvent).where(
                    MacroEvent.scheduled_time.is_not(None),
                    MacroEvent.scheduled_time >= now,
                    MacroEvent.scheduled_time <= now + timedelta(hours=24),
                    MacroEvent.importance >= 4,
                )
            )
        )
        .scalars()
        .all()
    )
    macro_risk = None
    if upcoming:
        macro_risk = min(100, 50 + 15 * len(upcoming))
        names = ", ".join(e.event_name for e in upcoming[:3])
        explanation.append(f"High-importance macro event(s) within 24h: {names}.")
    else:
        missing.append("macro calendar data (no provider configured)")

    # --- regime decision (ordered rules) ---
    if upcoming:
        regime = "event_risk"
    elif crypto_trend is None or breadth is None:
        regime = "neutral"
        explanation.append("Insufficient data for a directional call — defaulting to neutral.")
    elif volatility is not None and volatility >= 80 and crypto_trend <= 40:
        regime = "panic"
    elif breadth >= 80 and median_change >= 5:
        regime = "euphoric"
        explanation.append("Very broad rally — supportive but historically crowded.")
    elif crypto_trend >= 65 and breadth >= 55:
        regime = "risk_on"
    elif crypto_trend <= 35 or breadth <= 25:
        regime = "risk_off"
    else:
        regime = "neutral"

    confidence = 30
    if crypto_trend is not None:
        confidence += 20
    if breadth is not None:
        confidence += 20
    if not missing:
        confidence += 15
    confidence = min(confidence, 85)
    if missing:
        explanation.append("Missing inputs (confidence reduced): " + "; ".join(missing) + ".")

    bucket = hour_bucket()
    snapshot = (
        await session.execute(
            select(MarketRegimeSnapshot).where(MarketRegimeSnapshot.timestamp == bucket)
        )
    ).scalar_one_or_none()
    if snapshot is None:
        snapshot = MarketRegimeSnapshot(timestamp=bucket, regime=regime)
        session.add(snapshot)
    snapshot.regime = regime
    snapshot.confidence_score = confidence
    snapshot.crypto_trend_score = crypto_trend
    snapshot.breadth_score = breadth
    snapshot.volatility_score = volatility
    snapshot.macro_risk_score = macro_risk
    snapshot.explanation = explanation
    snapshot.meta = {"missing": missing, "liquid_sample": len(changes)}
    await session.commit()
    return snapshot


async def latest_regime(session: AsyncSession) -> MarketRegimeSnapshot | None:
    return (
        await session.execute(
            select(MarketRegimeSnapshot)
            .order_by(MarketRegimeSnapshot.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def regime_out(snapshot: MarketRegimeSnapshot | None) -> dict[str, Any]:
    if snapshot is None:
        return {
            "regime": "unavailable",
            "confidence": None,
            "explanation": [
                "No regime snapshot yet — run the score/regime jobs first."
            ],
        }
    return {
        "regime": snapshot.regime,
        "confidence": snapshot.confidence_score,
        "crypto_trend_score": snapshot.crypto_trend_score,
        "breadth_score": snapshot.breadth_score,
        "volatility_score": snapshot.volatility_score,
        "macro_risk_score": snapshot.macro_risk_score,
        "computed_at": snapshot.timestamp,
        "explanation": list(snapshot.explanation),
        "missing_inputs": list((snapshot.meta or {}).get("missing", [])),
    }


async def list_macro_events(
    session: AsyncSession, *, upcoming_only: bool = False, limit: int = 50
) -> list[dict[str, Any]]:
    query = select(MacroEvent).order_by(MacroEvent.scheduled_time.desc().nulls_last())
    if upcoming_only:
        query = query.where(MacroEvent.scheduled_time >= datetime.now(UTC))
    rows = (await session.execute(query.limit(min(limit, 200)))).scalars().all()
    return [
        {
            "event_name": r.event_name,
            "country": r.country,
            "event_type": r.event_type,
            "scheduled_time": r.scheduled_time,
            "importance": r.importance,
            "forecast": float(r.forecast_value) if r.forecast_value is not None else None,
            "actual": float(r.actual_value) if r.actual_value is not None else None,
            "surprise": float(r.surprise_value) if r.surprise_value is not None else None,
            "sentiment": r.sentiment,
        }
        for r in rows
    ]
