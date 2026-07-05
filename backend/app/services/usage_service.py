"""Provider usage recording (hourly buckets).

Adapters in later phases are REQUIRED to call ``record_usage`` — this is a
code-review checklist item. The AI budget gates (Phase 8) sum these rows.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.provider_usage import ProviderUsage


def hour_bucket(moment: datetime | None = None) -> datetime:
    moment = moment or datetime.now(UTC)
    return moment.replace(minute=0, second=0, microsecond=0)


async def record_usage(
    session: AsyncSession,
    provider: str,
    *,
    requests: int = 1,
    errors: int = 0,
    rate_limited: int = 0,
    tokens_input: int | None = None,
    tokens_output: int | None = None,
    cost_usd: Decimal | float | None = None,
    moment: datetime | None = None,
) -> ProviderUsage:
    window = hour_bucket(moment)

    async def _apply(row: ProviderUsage) -> ProviderUsage:
        row.request_count += requests
        row.error_count += errors
        row.rate_limited_count += rate_limited
        if tokens_input is not None:
            row.tokens_input = (row.tokens_input or 0) + tokens_input
        if tokens_output is not None:
            row.tokens_output = (row.tokens_output or 0) + tokens_output
        if cost_usd is not None:
            current = (
                Decimal(str(row.estimated_cost_usd))
                if row.estimated_cost_usd is not None
                else Decimal("0")
            )
            row.estimated_cost_usd = current + Decimal(str(cost_usd))
        await session.commit()
        return row

    result = await session.execute(
        select(ProviderUsage).where(
            ProviderUsage.provider == provider,
            ProviderUsage.window_start == window,
        )
    )
    row = result.scalar_one_or_none()
    if row is not None:
        return await _apply(row)

    row = ProviderUsage(provider=provider, window_start=window)
    session.add(row)
    try:
        await session.flush()
    except IntegrityError:
        # Concurrent insert of the same bucket — re-read and increment.
        await session.rollback()
        result = await session.execute(
            select(ProviderUsage).where(
                ProviderUsage.provider == provider,
                ProviderUsage.window_start == window,
            )
        )
        row = result.scalar_one()
    return await _apply(row)


async def get_usage(
    session: AsyncSession,
    provider: str | None = None,
    since: datetime | None = None,
) -> list[ProviderUsage]:
    query = select(ProviderUsage).order_by(ProviderUsage.window_start.desc())
    if provider is not None:
        query = query.where(ProviderUsage.provider == provider)
    if since is not None:
        query = query.where(ProviderUsage.window_start >= since)
    result = await session.execute(query)
    return list(result.scalars().all())
