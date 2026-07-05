from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import fakeredis.aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.rate_limit import increment_and_check
from app.services.usage_service import get_usage, hour_bucket, record_usage


def test_hour_bucket_truncation() -> None:
    moment = datetime(2026, 7, 4, 13, 42, 31, 123456, tzinfo=UTC)
    assert hour_bucket(moment) == datetime(2026, 7, 4, 13, 0, 0, tzinfo=UTC)


async def test_record_usage_increments_single_bucket(session: AsyncSession) -> None:
    moment = datetime(2026, 7, 4, 13, 15, tzinfo=UTC)
    await record_usage(session, "coingecko", moment=moment)
    await record_usage(session, "coingecko", errors=1, rate_limited=1, moment=moment)

    rows = await get_usage(session, "coingecko")
    assert len(rows) == 1
    row = rows[0]
    assert row.request_count == 2
    assert row.error_count == 1
    assert row.rate_limited_count == 1


async def test_record_usage_tokens_and_cost(session: AsyncSession) -> None:
    moment = datetime(2026, 7, 4, 14, 5, tzinfo=UTC)
    await record_usage(
        session, "anthropic", tokens_input=1000, tokens_output=500,
        cost_usd=Decimal("0.015"), moment=moment,
    )
    await record_usage(
        session, "anthropic", tokens_input=2000, tokens_output=700,
        cost_usd=Decimal("0.025"), moment=moment,
    )
    rows = await get_usage(session, "anthropic")
    assert rows[0].tokens_input == 3000
    assert rows[0].tokens_output == 1200
    assert Decimal(str(rows[0].estimated_cost_usd)) == Decimal("0.040")


async def test_record_usage_separate_providers_and_windows(
    session: AsyncSession,
) -> None:
    await record_usage(session, "coingecko", moment=datetime(2026, 7, 4, 13, 5, tzinfo=UTC))
    await record_usage(session, "coingecko", moment=datetime(2026, 7, 4, 14, 5, tzinfo=UTC))
    await record_usage(session, "ccxt", moment=datetime(2026, 7, 4, 13, 5, tzinfo=UTC))

    assert len(await get_usage(session, "coingecko")) == 2
    assert len(await get_usage(session)) == 3
    since = datetime(2026, 7, 4, 14, 0, tzinfo=UTC)
    assert len(await get_usage(session, "coingecko", since=since)) == 1


async def test_rate_limit_fixed_window() -> None:
    redis_client = fakeredis.aioredis.FakeRedis()
    for expected_count in (1, 2, 3):
        result = await increment_and_check(
            redis_client, "anthropic:hourly", limit=3, window_seconds=3600
        )
        assert result.count == expected_count
        assert result.limited is False
    result = await increment_and_check(
        redis_client, "anthropic:hourly", limit=3, window_seconds=3600
    )
    assert result.limited is True
    assert result.remaining == 0
