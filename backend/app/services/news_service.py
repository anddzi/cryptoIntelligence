"""News pipeline (Phase 6): ingest -> dedup -> entity match -> classify ->
cluster -> score. Plus read-side queries for the news APIs."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.integrations.rss_feed import ArticleDTO
from app.models.asset import Asset
from app.models.news import NewsArticle, NewsEvent, NewsEventArticle, NewsEventAsset
from app.schemas.news import NewsArticleOut, NewsEventOut
from app.services import news_analysis as analysis
from app.services.market_service import get_asset_by_symbol
from app.services.usage_service import record_usage

logger = logging.getLogger(__name__)

CLUSTER_WINDOW_HOURS = 48
CLUSTER_SIMILARITY = 0.55
CONFIRM_CREDIBILITY = 85
CONFIRM_SOURCES = 2


async def _asset_dictionary(session: AsyncSession) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(Asset.id, Asset.symbol, Asset.name).where(Asset.is_active.is_(True))
        )
    ).all()
    return [{"id": r[0], "symbol": r[1], "name": r[2]} for r in rows]


async def _find_cluster(
    session: AsyncSession, tokens: set[str], event_type: str, now: datetime
) -> NewsEvent | None:
    window_start = now - timedelta(hours=CLUSTER_WINDOW_HOURS)
    candidates = (
        (
            await session.execute(
                select(NewsEvent).where(
                    NewsEvent.last_seen_at >= window_start,
                    NewsEvent.event_type == event_type,
                )
            )
        )
        .scalars()
        .all()
    )
    best: NewsEvent | None = None
    best_similarity = 0.0
    for event in candidates:
        event_tokens = set(event.meta.get("tokens", []))
        similarity = analysis.jaccard(tokens, event_tokens)
        if similarity >= CLUSTER_SIMILARITY and similarity > best_similarity:
            best, best_similarity = event, similarity
    return best


async def _rescore_event(session: AsyncSession, event: NewsEvent) -> None:
    article_rows = (
        await session.execute(
            select(NewsArticle)
            .join(NewsEventArticle, NewsEventArticle.article_id == NewsArticle.id)
            .where(NewsEventArticle.event_id == event.id)
        )
    ).scalars().all()
    sources = {a.source_name for a in article_rows if a.source_name}
    max_credibility = max((a.credibility_score or 0) for a in article_rows)
    event.sources_count = max(len(sources), 1)
    event.is_confirmed = (
        max_credibility >= CONFIRM_CREDIBILITY or len(sources) >= CONFIRM_SOURCES
    ) and not event.is_rumor
    event.impact_score, event.confidence_score = analysis.score_event(
        event.event_type or "other",
        sources_count=event.sources_count,
        max_credibility=max_credibility,
        rumor=event.is_rumor,
        confirmed=event.is_confirmed,
    )


async def ingest_articles(
    session: AsyncSession, articles: list[ArticleDTO], provider: str = "rss"
) -> dict[str, int]:
    """Idempotent: URL and content-hash duplicates are skipped."""
    now = datetime.now(UTC)
    assets = await _asset_dictionary(session)
    recent_hash_rows = (
        await session.execute(
            select(NewsArticle.content_hash).where(
                NewsArticle.fetched_at >= now - timedelta(days=7)
            )
        )
    ).scalars().all()
    seen_hashes = set(recent_hash_rows)

    stored = 0
    duplicates = 0
    events_touched: set[uuid.UUID] = set()

    for dto in articles:
        existing = (
            await session.execute(
                select(NewsArticle.id).where(NewsArticle.url == dto.url)
            )
        ).scalar_one_or_none()
        digest = analysis.content_hash(dto.title, dto.source_name)
        if existing is not None or digest in seen_hashes:
            duplicates += 1
            continue
        seen_hashes.add(digest)

        article = NewsArticle(
            provider=provider,
            source_name=dto.source_name,
            title=dto.title,
            url=dto.url,
            published_at=dto.published_at,
            content_hash=digest,
            raw_summary=dto.summary,
            credibility_score=dto.credibility,
        )
        session.add(article)
        await session.flush()
        stored += 1

        text = f"{dto.title}. {dto.summary or ''}"
        event_type = analysis.classify_event_type(text)
        rumor = analysis.is_rumor(text)
        sentiment = analysis.classify_sentiment(text, event_type)
        tokens = analysis.title_tokens(dto.title)

        event = await _find_cluster(session, tokens, event_type, now)
        if event is None:
            event = NewsEvent(
                title=dto.title,
                event_type=event_type,
                sentiment=sentiment,
                is_rumor=rumor,
                primary_source=dto.source_name,
                first_seen_at=dto.published_at or now,
                last_seen_at=dto.published_at or now,
                meta={"tokens": sorted(tokens)},
            )
            session.add(event)
            await session.flush()
            session.add(
                NewsEventArticle(event_id=event.id, article_id=article.id, is_primary=True)
            )
            # Entity matching on the article that created the event
            for match in analysis.match_assets(text, assets):
                session.add(
                    NewsEventAsset(
                        event_id=event.id,
                        asset_id=match["asset_id"],
                        relevance_score=match["relevance"],
                        direction=sentiment,
                        reason=match["reason"],
                    )
                )
        else:
            session.add(
                NewsEventArticle(event_id=event.id, article_id=article.id)
            )
            event.last_seen_at = dto.published_at or now
            event.is_rumor = event.is_rumor and rumor  # confirmation clears rumor
            merged = set(event.meta.get("tokens", [])) | tokens
            event.meta = {**event.meta, "tokens": sorted(merged)}

        await _rescore_event(session, event)
        events_touched.add(event.id)

    await record_usage(session, provider, requests=1)
    await session.commit()
    return {
        "records_processed": stored,
        "articles_stored": stored,
        "duplicates_skipped": duplicates,
        "events_touched": len(events_touched),
    }


def _event_to_out(
    event: NewsEvent, assets: list[tuple[str, int | None, str | None]]
) -> NewsEventOut:
    return NewsEventOut(
        event_id=str(event.id),
        title=event.title,
        event_type=event.event_type,
        sentiment=event.sentiment,
        impact_score=event.impact_score,
        confidence_score=event.confidence_score,
        is_confirmed=event.is_confirmed,
        is_rumor=event.is_rumor,
        primary_source=event.primary_source,
        sources_count=event.sources_count,
        first_seen_at=event.first_seen_at,
        last_seen_at=event.last_seen_at,
        affected_assets=[
            {"symbol": symbol, "relevance": relevance, "reason": reason}
            for symbol, relevance, reason in assets
        ],
    )


async def _affected_assets(
    session: AsyncSession, event_id: uuid.UUID
) -> list[tuple[str, int | None, str | None]]:
    rows = (
        await session.execute(
            select(Asset.symbol, NewsEventAsset.relevance_score, NewsEventAsset.reason)
            .join(NewsEventAsset, NewsEventAsset.asset_id == Asset.id)
            .where(NewsEventAsset.event_id == event_id)
            .order_by(NewsEventAsset.relevance_score.desc())
        )
    ).all()
    return [(r[0], r[1], r[2]) for r in rows]


async def list_events(
    session: AsyncSession,
    *,
    asset_symbol: str | None = None,
    event_type: str | None = None,
    min_impact: int | None = None,
    max_impact: int | None = None,
    confirmed: bool | None = None,
    sentiment: str | None = None,
    source: str | None = None,
    window_hours: int | None = None,
    limit: int = 50,
) -> list[NewsEventOut]:
    query = select(NewsEvent).order_by(NewsEvent.last_seen_at.desc())
    if window_hours is not None:
        since = datetime.now(UTC) - timedelta(hours=window_hours)
        query = query.where(NewsEvent.last_seen_at >= since)
    if sentiment:
        query = query.where(NewsEvent.sentiment == sentiment)
    if source:
        query = query.where(
            func.lower(NewsEvent.primary_source).like(f"%{source.lower()}%")
        )
    if max_impact is not None:
        query = query.where(NewsEvent.impact_score <= max_impact)
    if asset_symbol:
        asset = await get_asset_by_symbol(session, asset_symbol)
        query = query.join(
            NewsEventAsset, NewsEventAsset.event_id == NewsEvent.id
        ).where(NewsEventAsset.asset_id == asset.id)
    if event_type:
        query = query.where(NewsEvent.event_type == event_type)
    if min_impact is not None:
        query = query.where(NewsEvent.impact_score >= min_impact)
    if confirmed is not None:
        query = query.where(NewsEvent.is_confirmed.is_(confirmed))
    events = (await session.execute(query.limit(min(limit, 200)))).scalars().all()
    return [
        _event_to_out(event, await _affected_assets(session, event.id))
        for event in events
    ]


async def get_event(session: AsyncSession, event_id: str) -> NewsEventOut:
    try:
        parsed = uuid.UUID(event_id)
    except ValueError as exc:
        raise APIError("invalid_event_id", "event_id must be a UUID.", 400) from exc
    event = (
        await session.execute(select(NewsEvent).where(NewsEvent.id == parsed))
    ).scalar_one_or_none()
    if event is None:
        raise APIError("event_not_found", "Unknown news event.", 404)
    return _event_to_out(event, await _affected_assets(session, event.id))


async def list_articles(
    session: AsyncSession, *, limit: int = 50, offset: int = 0
) -> list[NewsArticleOut]:
    rows = (
        (
            await session.execute(
                select(NewsArticle)
                .order_by(NewsArticle.published_at.desc().nulls_last())
                .limit(min(limit, 200))
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return [
        NewsArticleOut(
            id=str(a.id),
            title=a.title,
            url=a.url,
            source_name=a.source_name,
            published_at=a.published_at,
            credibility_score=a.credibility_score,
        )
        for a in rows
    ]


async def news_scores_map(
    session: AsyncSession, window_days: int = 7
) -> dict[uuid.UUID, dict[str, Any]]:
    """asset_id -> best recent event summary for the Scoring Engine.
    Rumor-only cap (spec: rumor news score <= 55) is applied here."""
    since = datetime.now(UTC) - timedelta(days=window_days)
    rows = (
        await session.execute(
            select(NewsEvent, NewsEventAsset.asset_id)
            .join(NewsEventAsset, NewsEventAsset.event_id == NewsEvent.id)
            .where(NewsEvent.last_seen_at >= since)
        )
    ).all()
    best: dict[uuid.UUID, dict[str, Any]] = {}
    for event, asset_id in rows:
        impact = event.impact_score or 0
        confidence = event.confidence_score or 0
        raw = round(impact * confidence / 100)
        if event.is_rumor and not event.is_confirmed:
            raw = min(raw, 55)
        entry = {
            "score": raw,
            "sentiment": event.sentiment,
            "title": event.title,
            "is_confirmed": event.is_confirmed,
            "is_rumor": event.is_rumor,
            "impact": impact,
        }
        current = best.get(asset_id)
        if current is None or entry["score"] > current["score"]:
            best[asset_id] = entry
    return best


async def high_impact_events(
    session: AsyncSession, min_impact: int = 65, limit: int = 10
) -> list[NewsEventOut]:
    events = (
        (
            await session.execute(
                select(NewsEvent)
                .where(NewsEvent.impact_score >= min_impact)
                .order_by(NewsEvent.last_seen_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        _event_to_out(event, await _affected_assets(session, event.id))
        for event in events
    ]


async def count_events(session: AsyncSession) -> int:
    return (await session.execute(select(func.count()).select_from(NewsEvent))).scalar_one()
