"""Quant Intelligence Engine (Phase 11, MVP scope per 12_QUANT §16).

Implements: cross-sectional momentum, relative strength vs BTC/ETH,
correlation/beta, overextension, rule-based anomaly detection, and a
blended quant score. No execution, no private keys, decision-support
language only. Signals remain Experimental until Phase 12 validates them.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import APIError
from app.models.asset import Asset
from app.models.candle import Candle
from app.models.news import NewsEvent, NewsEventAsset
from app.models.quant import QuantMetric
from app.models.technical import TechnicalIndicator
from app.services.market_service import get_asset_by_symbol
from app.services.usage_service import hour_bucket

MIN_DAILY_BARS = 8
LOOKBACK_BARS = 31  # ~30 daily returns


async def _daily_closes(session: AsyncSession) -> dict[uuid.UUID, list[float]]:
    """Latest daily closes per asset (canonical exchange, ascending)."""
    rows = (
        await session.execute(
            select(Candle.asset_id, Candle.timestamp, Candle.close)
            .where(Candle.timeframe == "1d")
            .order_by(Candle.asset_id, Candle.timestamp.desc())
        )
    ).all()
    grouped: dict[uuid.UUID, list[float]] = {}
    for asset_id, _ts, close in rows:
        bucket = grouped.setdefault(asset_id, [])
        if len(bucket) < LOOKBACK_BARS:
            bucket.append(float(close))
    return {aid: list(reversed(closes)) for aid, closes in grouped.items()}


def _pct(closes: list[float], bars: int) -> float | None:
    if len(closes) <= bars or closes[-1 - bars] == 0:
        return None
    return (closes[-1] / closes[-1 - bars] - 1) * 100


def _returns(closes: list[float]) -> np.ndarray:
    arr = np.asarray(closes, dtype=float)
    return np.diff(arr) / arr[:-1]


def corr_beta(asset: list[float], benchmark: list[float]) -> tuple[float, float] | None:
    n = min(len(asset), len(benchmark))
    if n < MIN_DAILY_BARS:
        return None
    a = _returns(asset[-n:])
    b = _returns(benchmark[-n:])
    if a.std() == 0 or b.std() == 0:
        return None
    correlation = float(np.corrcoef(a, b)[0, 1])
    beta = float(np.cov(a, b)[0, 1] / np.var(b))
    return round(correlation, 3), round(beta, 3)


def overextension(
    dist_ema20_pct: float | None, rsi: float | None, change_24h: float | None
) -> tuple[int, list[str]]:
    score = 20
    lines: list[str] = []
    if dist_ema20_pct is not None:
        if abs(dist_ema20_pct) >= 15:
            score += 45
            lines.append(f"Price is {dist_ema20_pct:+.1f}% from EMA20 — heavily extended.")
        elif abs(dist_ema20_pct) >= 8:
            score += 28
            lines.append(f"Price is {dist_ema20_pct:+.1f}% from EMA20 — extended.")
    if rsi is not None:
        if rsi >= 85:
            score += 30
            lines.append(f"RSI {rsi:.0f} — extreme momentum.")
        elif rsi >= 75:
            score += 18
            lines.append(f"RSI {rsi:.0f} — stretched momentum.")
    if change_24h is not None and change_24h >= 15:
        score += 15
        lines.append(f"24h move {change_24h:+.1f}% — chase risk elevated.")
    return min(score, 100), lines


def detect_anomaly(
    *,
    change_24h: float | None,
    volume_spike_ratio: float | None,
    has_recent_news: bool,
    regime: str | None,
) -> tuple[int, str] | None:
    """First matching rule wins. Rules from 12_QUANT §12."""
    if change_24h is None:
        return None
    if change_24h > 10 and volume_spike_ratio is not None and volume_spike_ratio < 1.1:
        return 70, "price_up_without_volume"
    if (
        volume_spike_ratio is not None
        and volume_spike_ratio >= 2.5
        and abs(change_24h) < 2
    ):
        return 65, "volume_up_without_price"
    if change_24h > 15 and not has_recent_news:
        return 60, "price_up_without_news"
    if regime in {"risk_off", "panic"} and change_24h > 10:
        return 55, "moves_against_market_regime"
    return None


async def calculate_all(session: AsyncSession, settings: Settings) -> dict[str, int]:
    from app.services.regime_service import latest_regime

    closes = await _daily_closes(session)
    assets = (
        (
            await session.execute(
                select(Asset).where(
                    Asset.is_active.is_(True), Asset.asset_class != "stablecoin"
                )
            )
        )
        .scalars()
        .all()
    )
    by_symbol = {a.symbol: a for a in assets}
    btc_closes = closes.get(by_symbol["BTC"].id) if "BTC" in by_symbol else None
    eth_closes = closes.get(by_symbol["ETH"].id) if "ETH" in by_symbol else None

    # Latest 4h indicators (dist from EMA20, RSI, volume spike)
    latest_ind = (
        select(
            TechnicalIndicator.asset_id.label("asset_id"),
            func.max(TechnicalIndicator.timestamp).label("max_ts"),
        )
        .where(TechnicalIndicator.timeframe == "4h")
        .group_by(TechnicalIndicator.asset_id)
        .subquery()
    )
    indicator_rows = (
        await session.execute(
            select(TechnicalIndicator).join(
                latest_ind,
                and_(
                    TechnicalIndicator.asset_id == latest_ind.c.asset_id,
                    TechnicalIndicator.timestamp == latest_ind.c.max_ts,
                ),
            )
        )
    ).scalars().all()
    indicators = {row.asset_id: row for row in indicator_rows}

    from app.services.attention_service import _latest_tickers_with_assets

    tickers = {a.id: t for a, t in await _latest_tickers_with_assets(session)}
    news_cutoff = datetime.now(UTC) - timedelta(days=7)
    newsy = {
        r[0]
        for r in (
            await session.execute(
                select(NewsEventAsset.asset_id)
                .join(NewsEvent, NewsEvent.id == NewsEventAsset.event_id)
                .where(NewsEvent.last_seen_at >= news_cutoff)
            )
        ).all()
    }
    snapshot = await latest_regime(session)
    regime = snapshot.regime if snapshot else None

    # Cross-sectional momentum universe: blended 7d/30d return
    blended: dict[uuid.UUID, float] = {}
    for asset in assets:
        series = closes.get(asset.id)
        if not series or len(series) < MIN_DAILY_BARS:
            continue
        r7 = _pct(series, 7)
        r30 = _pct(series, min(30, len(series) - 1))
        if r7 is None:
            continue
        blended[asset.id] = 0.6 * r7 + 0.4 * (r30 if r30 is not None else r7)
    ordered = sorted(blended.items(), key=lambda kv: kv[1], reverse=True)
    rank_of = {aid: index + 1 for index, (aid, _v) in enumerate(ordered)}
    universe = len(ordered)

    bucket = hour_bucket()
    computed = 0
    for asset in assets:
        series = closes.get(asset.id)
        if not series or len(series) < MIN_DAILY_BARS:
            continue
        explanation: list[str] = []
        r7 = _pct(series, 7)
        rank = rank_of.get(asset.id)
        momentum = (
            round((1 - (rank - 1) / universe) * 100) if rank and universe > 1 else 50
        )
        if rank:
            explanation.append(
                f"Cross-sectional momentum rank {rank}/{universe} "
                f"(blended 7d/30d return {blended[asset.id]:+.1f}%)."
            )

        rs_btc = rs_eth = None
        if btc_closes and r7 is not None and asset.symbol != "BTC":
            btc_r7 = _pct(btc_closes, 7)
            if btc_r7 is not None:
                rs_btc = round(r7 - btc_r7, 2)
                explanation.append(f"7d return vs BTC: {rs_btc:+.1f} pp.")
        if eth_closes and r7 is not None and asset.symbol != "ETH":
            eth_r7 = _pct(eth_closes, 7)
            if eth_r7 is not None:
                rs_eth = round(r7 - eth_r7, 2)

        correlation = beta = None
        if btc_closes and asset.symbol != "BTC":
            cb = corr_beta(series, btc_closes)
            if cb:
                correlation, beta = cb
                explanation.append(f"BTC correlation {correlation:+.2f}, beta {beta:.2f}.")

        indicator = indicators.get(asset.id)
        ticker = tickers.get(asset.id)
        change_24h = (
            float(ticker.price_change_24h)
            if ticker is not None and ticker.price_change_24h is not None
            else None
        )
        dist = None
        rsi = None
        spike = None
        if indicator is not None:
            if indicator.ema_20 and series[-1]:
                dist = (series[-1] / float(indicator.ema_20) - 1) * 100
            rsi = float(indicator.rsi_14) if indicator.rsi_14 is not None else None
            spike = (
                float(indicator.volume_spike_ratio)
                if indicator.volume_spike_ratio is not None
                else None
            )
        over, over_lines = overextension(dist, rsi, change_24h)
        explanation.extend(over_lines)

        anomaly = detect_anomaly(
            change_24h=change_24h,
            volume_spike_ratio=spike,
            has_recent_news=asset.id in newsy,
            regime=regime,
        )
        anomaly_score, anomaly_type = anomaly if anomaly else (None, None)
        if anomaly_type:
            explanation.append(
                f"Anomaly: {anomaly_type.replace('_', ' ')} (score {anomaly_score})."
            )

        rs_component = 50.0
        if rs_btc is not None:
            rs_component = max(0.0, min(100.0, 50 + rs_btc * 3))
        quant = round(0.45 * momentum + 0.25 * rs_component + 0.30 * (100 - over))

        row = (
            await session.execute(
                select(QuantMetric).where(
                    QuantMetric.asset_id == asset.id,
                    QuantMetric.timeframe == "1d",
                    QuantMetric.timestamp == bucket,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = QuantMetric(asset_id=asset.id, timeframe="1d", timestamp=bucket)
            session.add(row)
        row.momentum_score = momentum
        row.market_rank = rank
        row.relative_strength_btc = rs_btc
        row.relative_strength_eth = rs_eth
        row.correlation_btc = correlation
        row.beta_btc = beta
        row.overextension_score = over
        row.anomaly_score = anomaly_score
        row.anomaly_type = anomaly_type
        row.quant_score = quant
        row.explanation = explanation
        computed += 1

    await session.commit()
    return {"records_processed": computed, "computed": computed, "universe": universe}


async def latest_quant_map(session: AsyncSession) -> dict[uuid.UUID, QuantMetric]:
    latest = (
        select(
            QuantMetric.asset_id.label("asset_id"),
            func.max(QuantMetric.timestamp).label("max_ts"),
        )
        .group_by(QuantMetric.asset_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(QuantMetric).join(
                latest,
                and_(
                    QuantMetric.asset_id == latest.c.asset_id,
                    QuantMetric.timestamp == latest.c.max_ts,
                ),
            )
        )
    ).scalars().all()
    return {row.asset_id: row for row in rows}


def _row_out(symbol: str, row: QuantMetric) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "timestamp": row.timestamp,
        "quant_score": row.quant_score,
        "momentum_score": row.momentum_score,
        "market_rank": row.market_rank,
        "relative_strength_btc": float(row.relative_strength_btc)
        if row.relative_strength_btc is not None
        else None,
        "relative_strength_eth": float(row.relative_strength_eth)
        if row.relative_strength_eth is not None
        else None,
        "correlation_btc": float(row.correlation_btc)
        if row.correlation_btc is not None
        else None,
        "beta_btc": float(row.beta_btc) if row.beta_btc is not None else None,
        "overextension_score": row.overextension_score,
        "anomaly_score": row.anomaly_score,
        "anomaly_type": row.anomaly_type,
        "explanation": list(row.explanation),
        "validation_note": "Experimental — quant signals are not yet backtested.",
    }


async def get_quant(session: AsyncSession, symbol: str) -> dict[str, Any]:
    asset = await get_asset_by_symbol(session, symbol)
    row = (
        await session.execute(
            select(QuantMetric)
            .where(QuantMetric.asset_id == asset.id)
            .order_by(QuantMetric.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise APIError(
            "quant_unavailable",
            f"No quant metrics for {asset.symbol} yet — the asset needs daily "
            "candles and a quant job run.",
            404,
        )
    return _row_out(asset.symbol, row)


async def quant_overview(session: AsyncSession, limit: int = 8) -> dict[str, Any]:
    rows = await latest_quant_map(session)
    symbols = {
        r[0]: r[1]
        for r in (await session.execute(select(Asset.id, Asset.symbol))).all()
    }
    entries = [
        _row_out(symbols.get(aid, "?"), row) for aid, row in rows.items()
    ]
    leaders = sorted(
        (e for e in entries if e["relative_strength_btc"] is not None),
        key=lambda e: e["relative_strength_btc"],
        reverse=True,
    )[:limit]
    overextended = sorted(
        entries, key=lambda e: e["overextension_score"] or 0, reverse=True
    )[:limit]
    anomalies = sorted(
        (e for e in entries if e["anomaly_score"]),
        key=lambda e: e["anomaly_score"],
        reverse=True,
    )[:limit]
    return {
        "relative_strength_leaders": leaders,
        "most_overextended": overextended,
        "anomalies": anomalies,
    }
