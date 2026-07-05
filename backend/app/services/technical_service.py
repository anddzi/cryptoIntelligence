"""Persistence + API layer for the Technical Analysis Engine (Phase 4)."""

from __future__ import annotations

import logging
import uuid

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.models.asset import Asset
from app.models.candle import Candle
from app.models.technical import TechnicalIndicator, TechnicalScore
from app.schemas.technical import TechnicalOut
from app.services.market_service import get_asset_by_symbol
from app.services.technical_scoring import TechnicalAssessment, assess

logger = logging.getLogger(__name__)

TIMEFRAMES = ("15m", "1h", "4h", "1d")
CANDLE_LOOKBACK = 300


async def _load_candles(
    session: AsyncSession, asset_id: uuid.UUID, timeframe: str
) -> tuple[pd.DataFrame, str | None]:
    rows = (
        (
            await session.execute(
                select(Candle)
                .where(Candle.asset_id == asset_id, Candle.timeframe == timeframe)
                .order_by(Candle.timestamp.desc())
                .limit(CANDLE_LOOKBACK)
            )
        )
        .scalars()
        .all()
    )
    rows = list(reversed(rows))
    if not rows:
        return pd.DataFrame(), None
    frame = pd.DataFrame(
        {
            "timestamp": [r.timestamp for r in rows],
            "open": [float(r.open) for r in rows],
            "high": [float(r.high) for r in rows],
            "low": [float(r.low) for r in rows],
            "close": [float(r.close) for r in rows],
            "volume": [float(r.volume) if r.volume is not None else 0.0 for r in rows],
        }
    )
    return frame, rows[-1].exchange


async def _upsert_indicator_row(
    session: AsyncSession,
    asset_id: uuid.UUID,
    exchange: str | None,
    timeframe: str,
    assessment: TechnicalAssessment,
) -> None:
    ind = assessment.indicators
    existing = (
        await session.execute(
            select(TechnicalIndicator).where(
                TechnicalIndicator.asset_id == asset_id,
                TechnicalIndicator.timeframe == timeframe,
                TechnicalIndicator.timestamp == assessment.timestamp,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = TechnicalIndicator(
            asset_id=asset_id, timeframe=timeframe, timestamp=assessment.timestamp
        )
        session.add(existing)
    existing.exchange = exchange
    existing.meta = {**(existing.meta or {}), "close": ind.get("close")}
    for column in (
        "ema_20", "ema_50", "ema_200", "sma_20", "sma_50", "rsi_14",
        "macd", "macd_signal", "macd_histogram", "atr_14",
        "bollinger_upper", "bollinger_middle", "bollinger_lower",
        "volume_ma_20", "volume_spike_ratio",
    ):
        setattr(existing, column, ind.get(column))


async def _upsert_score_row(
    session: AsyncSession,
    asset_id: uuid.UUID,
    timeframe: str,
    assessment: TechnicalAssessment,
) -> None:
    existing = (
        await session.execute(
            select(TechnicalScore).where(
                TechnicalScore.asset_id == asset_id,
                TechnicalScore.timeframe == timeframe,
                TechnicalScore.timestamp == assessment.timestamp,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = TechnicalScore(
            asset_id=asset_id, timeframe=timeframe, timestamp=assessment.timestamp
        )
        session.add(existing)
    existing.technical_score = assessment.score
    existing.trend_state = assessment.trend_state
    existing.momentum_state = assessment.momentum_state
    existing.volatility_state = assessment.volatility_state
    existing.volume_state = assessment.volume_state
    existing.risk_flags = assessment.risk_flags
    existing.support_levels = assessment.support_levels
    existing.resistance_levels = assessment.resistance_levels
    existing.explanation = assessment.explanation
    existing.penalties = assessment.penalties


async def compute_for_asset(
    session: AsyncSession, asset_id: uuid.UUID, timeframe: str
) -> TechnicalAssessment | None:
    frame, exchange = await _load_candles(session, asset_id, timeframe)
    if frame.empty:
        return None
    assessment = assess(frame)
    if not assessment.insufficient_data:
        await _upsert_indicator_row(session, asset_id, exchange, timeframe, assessment)
    await _upsert_score_row(session, asset_id, timeframe, assessment)
    return assessment


async def calculate_all(session: AsyncSession) -> dict[str, int]:
    """Worker entry: recompute scores for every (asset, timeframe) with candles."""
    pairs = (
        await session.execute(
            select(Candle.asset_id, Candle.timeframe).group_by(
                Candle.asset_id, Candle.timeframe
            )
        )
    ).all()
    computed = 0
    skipped = 0
    for asset_id, timeframe in pairs:
        try:
            result = await compute_for_asset(session, asset_id, timeframe)
        except Exception:
            logger.exception(
                "Technical computation failed for asset=%s tf=%s", asset_id, timeframe
            )
            skipped += 1
            continue
        if result is None:
            skipped += 1
        else:
            computed += 1
    await session.commit()
    return {"records_processed": computed, "computed": computed, "skipped": skipped}


async def latest_scores_map(
    session: AsyncSession, timeframe: str = "4h"
) -> dict[uuid.UUID, int]:
    """asset_id -> latest technical_score for the given timeframe (screener join)."""
    latest = (
        select(
            TechnicalScore.asset_id.label("asset_id"),
            func.max(TechnicalScore.timestamp).label("max_ts"),
        )
        .where(TechnicalScore.timeframe == timeframe)
        .group_by(TechnicalScore.asset_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(TechnicalScore.asset_id, TechnicalScore.technical_score)
            .join(
                latest,
                (TechnicalScore.asset_id == latest.c.asset_id)
                & (TechnicalScore.timestamp == latest.c.max_ts),
            )
            .where(TechnicalScore.timeframe == timeframe)
        )
    ).all()
    return {asset_id: score for asset_id, score in rows}


async def latest_full_rows(
    session: AsyncSession, timeframe: str = "4h"
) -> dict[uuid.UUID, dict]:
    """asset_id -> {indicators, support_levels, resistance_levels} for the
    Alerts Engine. Indicators come from the latest stored indicator row."""
    latest = (
        select(
            TechnicalScore.asset_id.label("asset_id"),
            func.max(TechnicalScore.timestamp).label("max_ts"),
        )
        .where(TechnicalScore.timeframe == timeframe)
        .group_by(TechnicalScore.asset_id)
        .subquery()
    )
    score_rows = (
        await session.execute(
            select(TechnicalScore).join(
                latest,
                (TechnicalScore.asset_id == latest.c.asset_id)
                & (TechnicalScore.timestamp == latest.c.max_ts),
            ).where(TechnicalScore.timeframe == timeframe)
        )
    ).scalars().all()

    out: dict[uuid.UUID, dict] = {}
    for row in score_rows:
        indicator = (
            await session.execute(
                select(TechnicalIndicator)
                .where(
                    TechnicalIndicator.asset_id == row.asset_id,
                    TechnicalIndicator.timeframe == timeframe,
                )
                .order_by(TechnicalIndicator.timestamp.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        indicators: dict = {}
        if indicator is not None:
            ratio = indicator.volume_spike_ratio
            indicators["volume_spike_ratio"] = float(ratio) if ratio is not None else None
            # close approximated by bollinger middle context is wrong; store ema20
            # is wrong too — use the latest candle close via sma? Keep honest:
            # levels compare against the indicator-row bollinger middle is not
            # the close. We store close in meta at compute time instead.
            indicators["close"] = (indicator.meta or {}).get("close")
        out[row.asset_id] = {
            "indicators": indicators,
            "support_levels": [float(v) for v in row.support_levels],
            "resistance_levels": [float(v) for v in row.resistance_levels],
        }
    return out


async def get_technical(
    session: AsyncSession, symbol: str, timeframe: str
) -> TechnicalOut:
    asset = await get_asset_by_symbol(session, symbol)
    score_row = (
        await session.execute(
            select(TechnicalScore)
            .where(
                TechnicalScore.asset_id == asset.id,
                TechnicalScore.timeframe == timeframe,
            )
            .order_by(TechnicalScore.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if score_row is None:
        # Compute on demand (first request before the worker has run).
        assessment = await compute_for_asset(session, asset.id, timeframe)
        await session.commit()
        if assessment is None:
            raise APIError(
                "technical_unavailable",
                f"No {timeframe} candles stored for {asset.symbol}; technical "
                "analysis is unavailable. Run the candle sync first.",
                404,
            )
        return _assessment_to_out(asset, timeframe, assessment)

    indicator_row = (
        await session.execute(
            select(TechnicalIndicator)
            .where(
                TechnicalIndicator.asset_id == asset.id,
                TechnicalIndicator.timeframe == timeframe,
            )
            .order_by(TechnicalIndicator.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    indicators: dict[str, float | None] = {}
    if indicator_row is not None:
        for column in (
            "ema_20", "ema_50", "ema_200", "sma_20", "sma_50", "rsi_14",
            "macd", "macd_signal", "macd_histogram", "atr_14",
            "bollinger_upper", "bollinger_middle", "bollinger_lower",
            "volume_ma_20", "volume_spike_ratio",
        ):
            value = getattr(indicator_row, column)
            indicators[column] = float(value) if value is not None else None

    return TechnicalOut(
        symbol=asset.symbol,
        timeframe=timeframe,
        timestamp=score_row.timestamp,
        technical_score=score_row.technical_score,
        trend=score_row.trend_state,
        momentum=score_row.momentum_state,
        volatility=score_row.volatility_state,
        volume_state=score_row.volume_state,
        indicators=indicators,
        support_levels=[float(v) for v in score_row.support_levels],
        resistance_levels=[float(v) for v in score_row.resistance_levels],
        risk_flags=list(score_row.risk_flags),
        explanation=list(score_row.explanation),
        penalties=list(score_row.penalties),
    )


def _assessment_to_out(
    asset: Asset, timeframe: str, assessment: TechnicalAssessment
) -> TechnicalOut:
    return TechnicalOut(
        symbol=asset.symbol,
        timeframe=timeframe,
        timestamp=assessment.timestamp,
        technical_score=assessment.score,
        trend=assessment.trend_state,
        momentum=assessment.momentum_state,
        volatility=assessment.volatility_state,
        volume_state=assessment.volume_state,
        indicators=assessment.indicators,
        support_levels=assessment.support_levels,
        resistance_levels=assessment.resistance_levels,
        risk_flags=assessment.risk_flags,
        explanation=assessment.explanation,
        penalties=assessment.penalties,
    )
