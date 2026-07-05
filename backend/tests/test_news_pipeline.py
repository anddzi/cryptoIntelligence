from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.rss_feed import ArticleDTO
from app.models.asset import Asset
from app.models.news import NewsEvent, NewsEventAsset
from app.services import news_service
from tests.test_market_api import _seed

NOW = datetime.now(UTC)  # fresh per test run — alert windows depend on it


def dto(title: str, url: str, source: str, cred: int) -> ArticleDTO:
    return ArticleDTO(
        title=title, url=url, source_name=source, credibility=cred,
        published_at=NOW, summary=None,
    )


ARTICLES = [
    dto("Binance lists Solana staking token", "https://n/a1", "CoinDesk", 80),
    dto("Solana staking token gets Binance listing", "https://n/a2", "The Block", 78),
    dto("Binance lists Solana staking token", "https://n/a3", "CoinDesk", 80),  # hash dup
    dto("Ethereum protocol upgrade goes live on mainnet", "https://n/a4", "CoinDesk", 80),
    dto("Token XYZ reportedly facing SEC lawsuit, rumor says", "https://n/a5", "CryptoBlog", 55),
]


async def test_pipeline_dedup_cluster_confirm(session: AsyncSession) -> None:
    await _seed(session)
    result = await news_service.ingest_articles(session, ARTICLES)
    assert result["articles_stored"] == 4
    assert result["duplicates_skipped"] == 1  # a3 by content hash

    events = (await session.execute(select(NewsEvent))).scalars().all()
    assert len(events) == 3  # a1+a2 clustered, a4, a5

    listing = next(e for e in events if e.event_type == "listing")
    assert listing.sources_count == 2
    assert listing.is_confirmed is True  # two distinct sources
    assert listing.sentiment == "bullish"
    assert listing.impact_score is not None and listing.impact_score >= 70

    rumor = next(e for e in events if e.event_type == "lawsuit")
    assert rumor.is_rumor is True
    assert rumor.is_confirmed is False
    assert rumor.confidence_score is not None and rumor.confidence_score <= 45
    assert rumor.sentiment == "bearish"

    # Entity link: "Ethereum" name -> ETH asset
    eth = (
        await session.execute(select(Asset).where(Asset.symbol == "ETH"))
    ).scalar_one()
    upgrade = next(e for e in events if e.event_type == "protocol_upgrade")
    link = (
        await session.execute(
            select(NewsEventAsset).where(NewsEventAsset.event_id == upgrade.id)
        )
    ).scalar_one()
    assert link.asset_id == eth.id
    assert link.relevance_score == 85


async def test_pipeline_idempotent_rerun(session: AsyncSession) -> None:
    await _seed(session)
    await news_service.ingest_articles(session, ARTICLES)
    rerun = await news_service.ingest_articles(session, ARTICLES)
    assert rerun["articles_stored"] == 0
    assert rerun["duplicates_skipped"] == len(ARTICLES)
    events = (await session.execute(select(NewsEvent))).scalars().all()
    assert len(events) == 3  # unchanged


async def test_news_scores_map_rumor_capped(session: AsyncSession) -> None:
    await _seed(session)
    await news_service.ingest_articles(session, ARTICLES)
    scores = await news_service.news_scores_map(session)
    eth = (
        await session.execute(select(Asset).where(Asset.symbol == "ETH"))
    ).scalar_one()
    assert eth.id in scores
    entry = scores[eth.id]
    assert entry["score"] > 0
    assert entry["sentiment"] == "bullish"
