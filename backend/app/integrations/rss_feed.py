"""RSS adapter (Phase 6). Fetches configured feeds and normalizes entries.

Feed list and per-source credibility live in the rss provider's
non_secret_config; sensible defaults ship below. No key required.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from time import mktime
from typing import Any

import feedparser
import httpx

from app.integrations.base import (
    IntegrationProvider,
    IntegrationStatus,
    IntegrationTestResult,
)

logger = logging.getLogger(__name__)

DEFAULT_FEEDS: list[dict[str, Any]] = [
    {
        "name": "CoinDesk",
        "url": "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "credibility": 80,
    },
    {"name": "Cointelegraph", "url": "https://cointelegraph.com/rss", "credibility": 72},
    {"name": "Decrypt", "url": "https://decrypt.co/feed", "credibility": 72},
    {"name": "Bitcoin Magazine", "url": "https://bitcoinmagazine.com/feed", "credibility": 70},
    {"name": "The Block", "url": "https://www.theblock.co/rss.xml", "credibility": 78},
]
DEFAULT_CREDIBILITY = 60
_TIMEOUT = httpx.Timeout(20.0, connect=5.0)


@dataclass
class ArticleDTO:
    title: str
    url: str
    source_name: str
    credibility: int
    published_at: datetime | None
    summary: str | None


def parse_feed_content(
    content: str | bytes, source_name: str, credibility: int
) -> list[ArticleDTO]:
    """Pure parser — unit-testable without network."""
    parsed = feedparser.parse(content)
    articles: list[ArticleDTO] = []
    for entry in parsed.entries:
        title = (entry.get("title") or "").strip()
        url = (entry.get("link") or "").strip()
        if not title or not url:
            continue
        published: datetime | None = None
        struct = entry.get("published_parsed") or entry.get("updated_parsed")
        if struct is not None:
            try:
                published = datetime.fromtimestamp(mktime(struct), tz=UTC)
            except (ValueError, OverflowError):
                published = None
        summary = entry.get("summary")
        articles.append(
            ArticleDTO(
                title=title,
                url=url,
                source_name=source_name,
                credibility=credibility,
                published_at=published,
                summary=summary[:2000] if summary else None,
            )
        )
    return articles


class RSSFeedAdapter(IntegrationProvider):
    provider_name = "rss"
    required_for_mvp = False
    secret_fields: list[str] = []

    def __init__(self, feeds: list[dict[str, Any]] | None = None) -> None:
        self._feeds = feeds if feeds else DEFAULT_FEEDS

    async def test_connection(self) -> IntegrationTestResult:
        try:
            articles = await self._fetch_one(self._feeds[0])
        except Exception:
            logger.exception("RSS connectivity test failed")
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.ERROR,
                message="Could not fetch the first configured RSS feed.",
            )
        return IntegrationTestResult(
            ok=True,
            status=IntegrationStatus.CONNECTED,
            message=f"RSS OK — '{self._feeds[0]['name']}' returned {len(articles)} entries.",
        )

    async def _fetch_one(self, feed: dict[str, Any]) -> list[ArticleDTO]:
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
            response = await client.get(feed["url"])
            response.raise_for_status()
        return parse_feed_content(
            response.content,
            feed.get("name", "unknown"),
            int(feed.get("credibility", DEFAULT_CREDIBILITY)),
        )

    async def fetch_all(self) -> tuple[list[ArticleDTO], int]:
        """Returns (articles, failed_feed_count). One broken feed never
        blocks the rest — graceful degradation."""
        articles: list[ArticleDTO] = []
        failures = 0
        for feed in self._feeds:
            try:
                articles.extend(await self._fetch_one(feed))
            except Exception:
                failures += 1
                logger.warning("RSS feed failed: %s", feed.get("name"))
        return articles, failures
