"""Persistence + API layer for the Scoring Engine (Phase 7)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import APIError
from app.models.asset import Asset, AssetProviderMapping
from app.models.asset_score import AssetScore
from app.models.market_ticker import MarketTicker
from app.models.technical import TechnicalScore
from app.schemas.score import ScoreOut, TopScoreRow
from app.services import news_service
from app.services.market_service import get_asset_by_symbol
from app.services.scoring_engine import ScoreInput, combine
from app.services.usage_service import hour_bucket

logger = logging.getLogger(__name__)


async def _latest_tickers(session: AsyncSession) -> dict[uuid.UUID, MarketTicker]:
    latest = (
        select(
            MarketTicker.asset_id.label("asset_id"),
            func.max(MarketTicker.created_at).label("max_created"),
        )
        .group_by(MarketTicker.asset_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(MarketTicker).join(
                latest,
                and_(
                    MarketTicker.asset_id == latest.c.asset_id,
                    MarketTicker.created_at == latest.c.max_created,
                ),
            )
        )
    ).scalars().all()
    return {row.asset_id: row for row in rows}


async def _technical_map(
    session: AsyncSession, timeframe: str = "4h"
) -> dict[uuid.UUID, TechnicalScore]:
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
            select(TechnicalScore).join(
                latest,
                and_(
                    TechnicalScore.asset_id == latest.c.asset_id,
                    TechnicalScore.timestamp == latest.c.max_ts,
                ),
            ).where(TechnicalScore.timeframe == timeframe)
        )
    ).scalars().all()
    return {row.asset_id: row for row in rows}


async def _canonical_set(session: AsyncSession) -> set[uuid.UUID]:
    rows = (
        await session.execute(
            select(AssetProviderMapping.asset_id).where(
                AssetProviderMapping.provider == "ccxt_canonical",
                AssetProviderMapping.exchange.is_not(None),
            )
        )
    ).scalars().all()
    return set(rows)


def _to_float(value: Any) -> float | None:
    return float(value) if value is not None else None


async def calculate_all(session: AsyncSession, settings: Settings) -> dict[str, int]:
    from app.services.quant_service import latest_quant_map
    from app.services.regime_service import REGIME_ALIGNMENT, latest_regime

    quant_map = await latest_quant_map(session)
    regime_snapshot = await latest_regime(session)
    macro_alignment = (
        REGIME_ALIGNMENT.get(regime_snapshot.regime) if regime_snapshot else None
    )
    tickers = await _latest_tickers(session)
    technical = await _technical_map(session)
    news_map = await news_service.news_scores_map(session)
    canonical = await _canonical_set(session)
    bucket = hour_bucket()

    assets = (
        (
            await session.execute(select(Asset).where(Asset.is_active.is_(True)))
        )
        .scalars()
        .all()
    )
    computed = 0
    skipped = 0
    for asset in assets:
        ticker = tickers.get(asset.id)
        if ticker is None:
            skipped += 1
            continue
        tech_row = technical.get(asset.id)
        score_input = ScoreInput(
            price_change_24h=_to_float(ticker.price_change_24h),
            volume_24h=_to_float(ticker.volume_24h),
            market_cap=_to_float(ticker.market_cap),
            fdv=_to_float(ticker.fdv),
            circulating_supply=_to_float(asset.circulating_supply),
            total_supply=_to_float(asset.total_supply),
            market_cap_rank=asset.market_cap_rank,
            volume_data_stale=ticker.volume_data_stale,
            has_canonical_source=asset.id in canonical,
            asset_class=asset.asset_class,
            technical_score=tech_row.technical_score if tech_row else None,
            technical_risk_flags=list(tech_row.risk_flags) if tech_row else [],
            news=news_map.get(asset.id),
            quant_score=(
                quant_map[asset.id].quant_score if asset.id in quant_map else None
            ),
            macro_alignment=macro_alignment,
        )
        result = combine(settings, score_input)

        row = (
            await session.execute(
                select(AssetScore).where(
                    AssetScore.asset_id == asset.id, AssetScore.timestamp == bucket
                )
            )
        ).scalar_one_or_none()
        previous_status: str | None
        if row is None:
            previous_row = (
                await session.execute(
                    select(AssetScore)
                    .where(AssetScore.asset_id == asset.id)
                    .order_by(AssetScore.timestamp.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            previous_status = previous_row.status if previous_row else None
            row = AssetScore(asset_id=asset.id, timestamp=bucket)
            session.add(row)
        else:
            previous_status = row.status
        row.technical_score = result.technical_score
        row.fundamental_score = result.fundamental_score
        row.news_score = result.news_score
        row.quant_score = result.quant_score
        row.macro_score = result.macro_score
        row.social_score = result.social_score
        row.liquidity_score = result.liquidity_score
        row.risk_score = result.risk_score
        row.confidence_score = result.confidence_score
        row.overall_score = result.overall_score
        row.status = result.status
        row.main_reason = result.main_reason
        row.components_included = result.components_included
        row.required_confirmation = result.required_confirmation
        row.risk_flags = result.risk_flags
        row.explanation = result.explanation

        # Phase 12: every status TRANSITION becomes an immutable signal row
        # with the features known right now (no retro-reconstruction).
        if previous_status != result.status:
            from app.services.backtest_service import record_signal

            record_signal(
                session,
                asset_id=asset.id,
                status=result.status,
                signal_time=bucket,
                entry_price=_to_float(ticker.price_usd),
                features={
                    "previous_status": previous_status,
                    "overall_score": result.overall_score,
                    "technical_score": result.technical_score,
                    "liquidity_score": result.liquidity_score,
                    "risk_score": result.risk_score,
                    "confidence_score": result.confidence_score,
                    "quant_score": result.quant_score,
                    "regime": (
                        regime_snapshot.regime if regime_snapshot else None
                    ),
                    "risk_flags": result.risk_flags,
                },
            )
        computed += 1

    await session.commit()
    return {"records_processed": computed, "computed": computed, "skipped": skipped}


async def latest_score_rows(session: AsyncSession) -> dict[uuid.UUID, AssetScore]:
    latest = (
        select(
            AssetScore.asset_id.label("asset_id"),
            func.max(AssetScore.timestamp).label("max_ts"),
        )
        .group_by(AssetScore.asset_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(AssetScore).join(
                latest,
                and_(
                    AssetScore.asset_id == latest.c.asset_id,
                    AssetScore.timestamp == latest.c.max_ts,
                ),
            )
        )
    ).scalars().all()
    return {row.asset_id: row for row in rows}


_FLAG_SENTENCES = {
    "low_liquidity": (
        "Trading volume is very low — entering or exiting a position could "
        "move the price against you."
    ),
    "low_volume_mcap_ratio": (
        "Volume is thin relative to market cap — the price can move on very "
        "little money."
    ),
    "volume_data_stale": (
        "Volume data has not updated recently, so liquidity readings may be outdated."
    ),
    "no_major_exchange": (
        "Not listed on a major exchange (Binance/Coinbase/Kraken) — data "
        "quality and liquidity are weaker."
    ),
    "high_risk_pump": (
        "The price pumped hard on poor volume quality — a classic pattern "
        "that often reverses."
    ),
    "price_extended": (
        "The price has moved far from its recent averages — chasing here is riskier."
    ),
    "rsi_overbought": (
        "Momentum is stretched (RSI overbought) — short-term pullback risk is elevated."
    ),
    "high_volatility": (
        "Volatility is unusually high — expect larger swings in both directions."
    ),
    "weak_volume": "The current trend is not backed by strong volume.",
    "unconfirmed_news": "The main news driver is still an unconfirmed rumor.",
}

_COMPONENT_MISSING = {
    "technical": "Not enough candle history for technical analysis yet.",
    "news": "No recent news events are linked to this asset.",
    "fundamental": "Market-cap data is incomplete, so fundamentals were not scored.",
}


def build_summary(row: AssetScore, symbol: str) -> dict[str, Any]:
    """Deterministic plain-language summary (Phase 9.5 block D).
    Built entirely from stored scoring output — no AI involved."""
    explanation = dict(row.explanation or {})
    caps = list(explanation.get("caps_applied", []))
    components = set(row.components_included or [])

    working_for: list[str] = []
    if row.technical_score is not None and row.technical_score >= 60:
        working_for.append(
            f"The technical picture is constructive (score {row.technical_score}/100)."
        )
    if (row.liquidity_score or 0) >= 60:
        working_for.append(
            f"Liquidity is healthy (score {row.liquidity_score}/100) — "
            "the asset trades actively on a major venue."
        )
    if row.news_score is not None and row.news_score >= 60:
        working_for.append(
            f"A recent news catalyst is supportive (news score {row.news_score}/100)."
        )
    if row.fundamental_score is not None and row.fundamental_score >= 60:
        working_for.append(
            f"Basic fundamentals look solid (score {row.fundamental_score}/100)."
        )
    if not working_for:
        working_for.append("No component currently stands out in this asset's favor.")

    working_against: list[str] = [
        _FLAG_SENTENCES.get(flag, flag.replace("_", " ").capitalize() + ".")
        for flag in (row.risk_flags or [])
    ]
    if not working_against:
        working_against.append("No elevated risk flags right now.")

    missing: list[str] = [
        _COMPONENT_MISSING[name]
        for name in ("technical", "news", "fundamental")
        if name not in components
    ]
    missing.append(
        "Backtesting does not exist yet in MVP v1 — every signal is experimental."
    )

    what = (
        f"{symbol} is currently rated \"{row.status}\" with a combined score of "
        f"{row.overall_score}/100 (confidence {row.confidence_score}/100)."
    )

    return {
        "what": what,
        "why": row.main_reason or "",
        "hard_limits": caps,
        "working_for": working_for,
        "working_against": working_against,
        "needs_confirmation": list(row.required_confirmation or []),
        "missing": missing,
    }


def _row_to_out(symbol: str, row: AssetScore) -> ScoreOut:
    return ScoreOut(
        symbol=symbol,
        timestamp=row.timestamp,
        technical_score=row.technical_score,
        fundamental_score=row.fundamental_score,
        news_score=row.news_score,
        quant_score=row.quant_score,
        macro_score=row.macro_score,
        liquidity_score=row.liquidity_score,
        risk_score=row.risk_score,
        confidence_score=row.confidence_score,
        overall_score=row.overall_score,
        status=row.status,
        main_reason=row.main_reason,
        components_included=list(row.components_included),
        required_confirmation=list(row.required_confirmation),
        risk_flags=list(row.risk_flags),
        explanation=dict(row.explanation),
        summary=build_summary(row, symbol),
    )


async def get_score(session: AsyncSession, symbol: str) -> ScoreOut:
    asset = await get_asset_by_symbol(session, symbol)
    row = (
        await session.execute(
            select(AssetScore)
            .where(AssetScore.asset_id == asset.id)
            .order_by(AssetScore.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise APIError(
            "score_unavailable",
            f"No combined score computed for {asset.symbol} yet. "
            "Run the scoring job first.",
            404,
        )
    return _row_to_out(asset.symbol, row)


async def top_scores(
    session: AsyncSession,
    *,
    status: str | None = None,
    min_score: int | None = None,
    limit: int = 20,
    include_stablecoins: bool = False,
) -> list[TopScoreRow]:
    score_rows = await latest_score_rows(session)
    asset_rows = (
        await session.execute(
            select(Asset).where(Asset.id.in_(list(score_rows.keys())))
        )
    ).scalars().all()
    symbol_map = {asset.id: asset for asset in asset_rows}

    out: list[TopScoreRow] = []
    for asset_id, row in score_rows.items():
        if status is not None and row.status != status:
            continue
        if min_score is not None and (row.overall_score or 0) < min_score:
            continue
        asset = symbol_map.get(asset_id)
        if asset is None:
            continue
        if not include_stablecoins and asset.asset_class == "stablecoin":
            continue
        out.append(
            TopScoreRow(
                symbol=asset.symbol,
                name=asset.name,
                overall_score=row.overall_score,
                status=row.status,
                confidence_score=row.confidence_score,
                risk_score=row.risk_score,
                main_reason=row.main_reason,
            )
        )
    out.sort(key=lambda r: r.overall_score or 0, reverse=True)
    return out[: min(limit, 100)]
