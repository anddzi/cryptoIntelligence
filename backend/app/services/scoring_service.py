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
            technical_score=tech_row.technical_score if tech_row else None,
            technical_risk_flags=list(tech_row.risk_flags) if tech_row else [],
            news=news_map.get(asset.id),
        )
        result = combine(settings, score_input)

        row = (
            await session.execute(
                select(AssetScore).where(
                    AssetScore.asset_id == asset.id, AssetScore.timestamp == bucket
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = AssetScore(asset_id=asset.id, timestamp=bucket)
            session.add(row)
        row.technical_score = result.technical_score
        row.fundamental_score = result.fundamental_score
        row.news_score = result.news_score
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


def _row_to_out(symbol: str, row: AssetScore) -> ScoreOut:
    return ScoreOut(
        symbol=symbol,
        timestamp=row.timestamp,
        technical_score=row.technical_score,
        fundamental_score=row.fundamental_score,
        news_score=row.news_score,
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
