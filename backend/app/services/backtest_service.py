"""Backtesting & Validation (Phase 12).

Honesty rules (14_BACKTESTING):
  * a signal row is written the moment a status transition happens, with
    the features known AT THAT TIME — nothing is reconstructed later;
  * future returns are filled only from candles whose timestamps are at or
    after the window boundary, which by construction lie in the past when
    the updater runs — look-ahead is structurally impossible;
  * windows that have not elapsed stay NULL and are excluded from stats;
  * validation stats power the "Experimental" labeling. "Strong Setup"
    remains unreachable in the ladder until a future release wires
    validated stats into the status engine — deliberately conservative.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from statistics import mean, median
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.models.backtesting import BacktestRun, SignalHistory
from app.models.candle import Candle

WINDOWS: dict[str, timedelta] = {
    "4h": timedelta(hours=4),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}
_FIELD = {
    "4h": "future_return_4h",
    "24h": "future_return_24h",
    "7d": "future_return_7d",
}


def record_signal(
    session: AsyncSession,
    *,
    asset_id: uuid.UUID,
    status: str | None,
    signal_time: datetime,
    entry_price: float | None,
    features: dict[str, Any],
) -> None:
    """Append-only. Called by the scoring service on status transitions."""
    session.add(
        SignalHistory(
            asset_id=asset_id,
            signal_type=f"status:{status}",
            signal_time=signal_time,
            entry_price=entry_price,
            features=features,
        )
    )


def _aware(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt


async def _close_at_or_after(
    session: AsyncSession, asset_id: uuid.UUID, boundary: datetime
) -> float | None:
    """First candle close at/after the boundary. 1h preferred, 4h fallback.
    Must be within 2 days of the boundary — otherwise the gap is too wide
    to call it 'the price at that time'."""
    for timeframe in ("1h", "4h"):
        row = (
            await session.execute(
                select(Candle.close, Candle.timestamp)
                .where(
                    Candle.asset_id == asset_id,
                    Candle.timeframe == timeframe,
                    Candle.timestamp >= boundary,
                )
                .order_by(Candle.timestamp.asc())
                .limit(1)
            )
        ).first()
        if row is not None and _aware(row[1]) - boundary <= timedelta(days=2):
            return float(row[0])
    return None


async def update_future_returns(
    session: AsyncSession, batch_limit: int = 500
) -> dict[str, int]:
    now = datetime.now(UTC)
    rows = (
        (
            await session.execute(
                select(SignalHistory)
                .where(SignalHistory.future_return_7d.is_(None))
                .order_by(SignalHistory.signal_time.asc())
                .limit(batch_limit)
            )
        )
        .scalars()
        .all()
    )
    filled = 0
    for signal in rows:
        signal_time = _aware(signal.signal_time)
        entry = float(signal.entry_price) if signal.entry_price is not None else None
        if entry is None:
            entry = await _close_at_or_after(session, signal.asset_id, signal_time)
            if entry is not None:
                signal.entry_price = entry
        if entry is None or entry == 0:
            continue
        for window, delta in WINDOWS.items():
            field = _FIELD[window]
            if getattr(signal, field) is not None:
                continue
            boundary = signal_time + delta
            if boundary > now:
                continue  # window not elapsed — NEVER filled early
            exit_price = await _close_at_or_after(session, signal.asset_id, boundary)
            if exit_price is None:
                continue
            setattr(signal, field, round((exit_price / entry - 1) * 100, 4))
            filled += 1
    await session.commit()
    return {"records_processed": filled, "returns_filled": filled, "scanned": len(rows)}


def _window_stats(values: list[float]) -> dict[str, Any] | None:
    if not values:
        return None
    wins = sum(1 for v in values if v > 0)
    return {
        "samples": len(values),
        "win_rate": round(wins / len(values) * 100, 1),
        "avg_return": round(mean(values), 2),
        "median_return": round(median(values), 2),
    }


def _signal_metrics(signals: list[SignalHistory]) -> dict[str, Any]:
    metrics: dict[str, Any] = {"samples": len(signals)}
    for window in WINDOWS:
        field = _FIELD[window]
        values = [
            float(getattr(s, field))
            for s in signals
            if getattr(s, field) is not None
        ]
        metrics[window] = _window_stats(values)
    day_values = [
        float(s.future_return_24h) for s in signals if s.future_return_24h is not None
    ]
    metrics["false_positive_rate"] = (
        round(sum(1 for v in day_values if v < 0) / len(day_values) * 100, 1)
        if day_values
        else None
    )
    by_regime: dict[str, list[float]] = {}
    for signal in signals:
        if signal.future_return_24h is None:
            continue
        regime = (signal.features or {}).get("regime") or "unknown"
        by_regime.setdefault(regime, []).append(float(signal.future_return_24h))
    metrics["by_regime_24h"] = {
        regime: {"samples": len(vals), "avg_return": round(mean(vals), 2)}
        for regime, vals in sorted(by_regime.items())
    }
    return metrics


async def validation_stats(session: AsyncSession) -> list[dict[str, Any]]:
    rows = (
        (await session.execute(select(SignalHistory))).scalars().all()
    )
    grouped: dict[str, list[SignalHistory]] = {}
    for signal in rows:
        grouped.setdefault(signal.signal_type, []).append(signal)
    out = []
    for signal_type, signals in sorted(grouped.items()):
        metrics = _signal_metrics(signals)
        metrics["signal_type"] = signal_type
        day = metrics.get("24h")
        metrics["verdict"] = (
            "insufficient_data"
            if not day or day["samples"] < 20
            else "supportive"
            if day["win_rate"] >= 55 and day["avg_return"] > 0
            else "not_supportive"
        )
        out.append(metrics)
    return out


async def run_backtest(
    session: AsyncSession,
    *,
    name: str,
    strategy: dict[str, Any],
    period_days: int = 90,
) -> BacktestRun:
    status = strategy.get("status")
    if not status:
        raise APIError(
            "invalid_strategy",
            "Strategy requires a 'status' to test (e.g. 'Potential Setup').",
            400,
        )
    period_end = datetime.now(UTC)
    period_start = period_end - timedelta(days=max(1, min(period_days, 365)))
    signals = (
        (
            await session.execute(
                select(SignalHistory).where(
                    SignalHistory.signal_type == f"status:{status}",
                    SignalHistory.signal_time >= period_start,
                )
            )
        )
        .scalars()
        .all()
    )

    def passes(signal: SignalHistory) -> bool:
        features = signal.features or {}
        for key, feature in (
            ("min_overall_score", "overall_score"),
            ("min_liquidity_score", "liquidity_score"),
            ("min_technical_score", "technical_score"),
        ):
            threshold = strategy.get(key)
            if threshold is not None:
                value = features.get(feature)
                if value is None or value < threshold:
                    return False
        max_risk = strategy.get("max_risk_score")
        if max_risk is not None:
            value = features.get("risk_score")
            if value is None or value > max_risk:
                return False
        return True

    matched = [s for s in signals if passes(s)]
    metrics = _signal_metrics(matched)
    metrics["signals_considered"] = len(signals)
    metrics["signals_matched"] = len(matched)
    metrics["note"] = (
        "Descriptive statistics over recorded signals — not a promise of "
        "future performance. Windows that have not elapsed are excluded."
    )

    run = BacktestRun(
        name=name,
        strategy=strategy,
        period_start=period_start,
        period_end=period_end,
        metrics=metrics,
    )
    session.add(run)
    await session.commit()
    return run


async def list_runs(session: AsyncSession, limit: int = 20) -> list[BacktestRun]:
    return list(
        (
            await session.execute(
                select(BacktestRun)
                .order_by(BacktestRun.created_at.desc())
                .limit(min(limit, 100))
            )
        )
        .scalars()
        .all()
    )


async def get_run(session: AsyncSession, run_id: str) -> BacktestRun:
    try:
        parsed = uuid.UUID(run_id)
    except ValueError as exc:
        raise APIError("invalid_run_id", "run_id must be a UUID.", 400) from exc
    run = (
        await session.execute(select(BacktestRun).where(BacktestRun.id == parsed))
    ).scalar_one_or_none()
    if run is None:
        raise APIError("run_not_found", "Unknown backtest run.", 404)
    return run
