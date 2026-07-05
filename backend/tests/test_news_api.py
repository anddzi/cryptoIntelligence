from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import news_service
from tests.test_market_api import _seed
from tests.test_news_pipeline import ARTICLES


async def _seed_news(session: AsyncSession) -> None:
    await _seed(session)
    await news_service.ingest_articles(session, ARTICLES)


async def test_events_endpoint_filters(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_news(session)

    response = await client.get("/api/news/events", headers=auth_headers)
    assert response.status_code == 200
    assert len(response.json()) == 3

    response = await client.get(
        "/api/news/events", headers=auth_headers, params={"confirmed": True}
    )
    events = response.json()
    assert len(events) == 1 and events[0]["event_type"] == "listing"

    response = await client.get(
        "/api/news/events", headers=auth_headers, params={"min_impact": 70}
    )
    assert all(e["impact_score"] >= 70 for e in response.json())

    response = await client.get(
        "/api/news/events", headers=auth_headers, params={"asset": "eth"}
    )
    events = response.json()
    assert len(events) == 1
    assert events[0]["event_type"] == "protocol_upgrade"
    assert events[0]["affected_assets"][0]["symbol"] == "ETH"


async def test_event_detail_and_errors(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_news(session)
    listing = next(
        e for e in (await client.get("/api/news/events", headers=auth_headers)).json()
        if e["event_type"] == "listing"
    )
    response = await client.get(
        f"/api/news/events/{listing['event_id']}", headers=auth_headers
    )
    assert response.json()["sources_count"] == 2

    assert (
        await client.get("/api/news/events/not-a-uuid", headers=auth_headers)
    ).status_code == 400
    assert (
        await client.get(
            "/api/news/events/00000000-0000-0000-0000-000000000000",
            headers=auth_headers,
        )
    ).status_code == 404


async def test_articles_endpoint(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_news(session)
    response = await client.get("/api/news/articles", headers=auth_headers)
    articles = response.json()
    assert len(articles) == 4
    assert all("url" in a and "credibility_score" in a for a in articles)
