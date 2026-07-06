"""Read-side market queries: screener, overview, asset lookups.

Liquidity risk flags here are informational Phase 2 flags derived from the
hard-filter thresholds (docs/liquidity_filter.md); status caps themselves
land with the Scoring Engine (Phase 7), which is why ``status`` stays null.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import APIError
from app.models.asset import Asset, AssetProviderMapping
from app.models.asset_score import AssetScore
from app.models.market_ticker import MarketTicker
from app.models.news import NewsEvent, NewsEventAsset
from app.models.technical import TechnicalScore
from app.models.watchlist_item import WatchlistItem
from app.schemas.asset import (
    AssetDetailOut,
    AssetListOut,
    AssetOut,
    CanonicalSourceOut,
    TickerOut,
)
from app.schemas.market import MarketOverviewOut, MoverOut, ScreenerOut, ScreenerRow

_TICKER_SORTS = {
    "market_cap", "volume_24h", "price", "price_change_1h",
    "price_change_24h", "price_change_7d", "volume_market_cap_ratio",
}
_SCORE_SORTS = {"overall_score", "liquidity_score", "risk_score", "confidence_score"}
_TECH_SORTS = {"technical_score"}
_SORTABLE = _TICKER_SORTS | _SCORE_SORTS | _TECH_SORTS | {"symbol"}

_TREND_STATES = {"bullish", "bearish", "sideways", "unknown"}
_MOMENTUM_STATES = {"strong", "weak", "neutral", "overbought", "oversold", "unknown"}
_VOLUME_STATES = {"spike", "above_average", "normal", "below_average", "unknown"}


def _latest_score_subquery() -> Any:
    latest = (
        select(
            AssetScore.asset_id.label("asset_id"),
            func.max(AssetScore.timestamp).label("max_ts"),
        )
        .group_by(AssetScore.asset_id)
        .subquery()
    )
    return (
        select(AssetScore)
        .join(
            latest,
            and_(
                AssetScore.asset_id == latest.c.asset_id,
                AssetScore.timestamp == latest.c.max_ts,
            ),
        )
        .subquery()
    )


def _latest_tech_subquery(timeframe: str = "4h") -> Any:
    latest = (
        select(
            TechnicalScore.asset_id.label("asset_id"),
            func.max(TechnicalScore.timestamp).label("max_ts"),
        )
        .where(TechnicalScore.timeframe == timeframe)
        .group_by(TechnicalScore.asset_id)
        .subquery()
    )
    return (
        select(TechnicalScore)
        .join(
            latest,
            and_(
                TechnicalScore.asset_id == latest.c.asset_id,
                TechnicalScore.timestamp == latest.c.max_ts,
            ),
        )
        .where(TechnicalScore.timeframe == timeframe)
        .subquery()
    )


def _latest_ticker_subquery() -> Any:
    return (
        select(
            MarketTicker.asset_id.label("asset_id"),
            func.max(MarketTicker.created_at).label("max_created"),
        )
        .group_by(MarketTicker.asset_id)
        .subquery()
    )


def _base_query(scores: Any, tech: Any) -> Select[Any]:
    latest = _latest_ticker_subquery()
    return (
        select(
            Asset,
            MarketTicker,
            WatchlistItem.id.label("watch_id"),
            scores.c.overall_score.label("s_overall"),
            scores.c.liquidity_score.label("s_liquidity"),
            scores.c.risk_score.label("s_risk"),
            scores.c.status.label("s_status"),
            tech.c.technical_score.label("t_score"),
            tech.c.trend_state.label("t_trend"),
            tech.c.momentum_state.label("t_momentum"),
            tech.c.volume_state.label("t_volume"),
        )
        .join(latest, latest.c.asset_id == Asset.id)
        .join(
            MarketTicker,
            and_(
                MarketTicker.asset_id == latest.c.asset_id,
                MarketTicker.created_at == latest.c.max_created,
            ),
        )
        .outerjoin(WatchlistItem, WatchlistItem.asset_id == Asset.id)
        .outerjoin(scores, scores.c.asset_id == Asset.id)
        .outerjoin(tech, tech.c.asset_id == Asset.id)
        .where(Asset.is_active.is_(True))
    )


def compute_risk_flags(
    settings: Settings,
    *,
    volume_24h: float | None,
    market_cap: float | None,
    volume_data_stale: bool,
) -> list[str]:
    flags: list[str] = []
    liq = settings.liquidity
    if volume_24h is None:
        flags.append("volume_unknown")
    elif float(volume_24h) < liq.min_volume_24h_usd:
        flags.append("low_liquidity")
    if volume_24h is not None and market_cap:
        if float(volume_24h) / float(market_cap) < liq.min_volume_market_cap_ratio:
            flags.append("low_volume_mcap_ratio")
    if volume_data_stale:
        flags.append("volume_data_stale")
    return flags


def _row_to_screener(
    settings: Settings,
    asset: Asset,
    ticker: MarketTicker,
    watch_id: uuid.UUID | None,
    row: Any,
    has_recent_news: bool = False,
) -> ScreenerRow:
    return ScreenerRow(
        asset_id=str(asset.id),
        symbol=asset.symbol,
        name=asset.name,
        asset_class=asset.asset_class,
        image_url=asset.image_url,
        price=float(ticker.price_usd) if ticker.price_usd is not None else None,
        price_change_1h=(
            float(ticker.price_change_1h) if ticker.price_change_1h is not None else None
        ),
        price_change_24h=(
            float(ticker.price_change_24h) if ticker.price_change_24h is not None else None
        ),
        price_change_7d=(
            float(ticker.price_change_7d) if ticker.price_change_7d is not None else None
        ),
        volume_24h=float(ticker.volume_24h) if ticker.volume_24h is not None else None,
        market_cap=float(ticker.market_cap) if ticker.market_cap is not None else None,
        fdv=float(ticker.fdv) if ticker.fdv is not None else None,
        volume_market_cap_ratio=(
            float(ticker.volume_market_cap_ratio)
            if ticker.volume_market_cap_ratio is not None
            else None
        ),
        technical_score=row["t_score"],
        overall_score=row["s_overall"],
        liquidity_score=row["s_liquidity"],
        risk_score=row["s_risk"],
        trend_state=row["t_trend"],
        momentum_state=row["t_momentum"],
        volume_state=row["t_volume"],
        has_recent_news=has_recent_news,
        risk_flags=compute_risk_flags(
            settings,
            volume_24h=ticker.volume_24h,
            market_cap=ticker.market_cap,
            volume_data_stale=ticker.volume_data_stale,
        ),
        status=row["s_status"],
        in_watchlist=watch_id is not None,
    )


async def screener(
    session: AsyncSession,
    settings: Settings,
    *,
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
    min_market_cap: float | None = None,
    max_market_cap: float | None = None,
    min_volume: float | None = None,
    min_volume_mcap_ratio: float | None = None,
    watchlist_only: bool = False,
    exclude_low_liquidity: bool = False,
    hide_stablecoins: bool = False,
    hide_stale: bool = False,
    major_exchange_only: bool = False,
    status: str | None = None,
    min_overall_score: int | None = None,
    max_overall_score: int | None = None,
    min_technical_score: int | None = None,
    max_technical_score: int | None = None,
    min_liquidity_score: int | None = None,
    max_liquidity_score: int | None = None,
    min_risk_score: int | None = None,
    max_risk_score: int | None = None,
    trend: str | None = None,
    momentum: str | None = None,
    volume_state: str | None = None,
    has_recent_news: bool = False,
    high_impact_news_only: bool = False,
    sort: str = "market_cap",
    order: str = "desc",
) -> ScreenerOut:
    if sort not in _SORTABLE:
        raise APIError(
            "invalid_sort",
            f"Unsupported sort field '{sort}'. Allowed: {', '.join(sorted(_SORTABLE))}.",
            400,
        )
    from app.services.scoring_engine import STATUS_LADDER

    if status is not None and status not in STATUS_LADDER:
        raise APIError(
            "invalid_status",
            f"Unknown status '{status}'. Allowed: {', '.join(STATUS_LADDER)}.",
            400,
        )
    for value, allowed, label in (
        (trend, _TREND_STATES, "trend"),
        (momentum, _MOMENTUM_STATES, "momentum"),
        (volume_state, _VOLUME_STATES, "volume_state"),
    ):
        if value is not None and value not in allowed:
            raise APIError(
                "invalid_filter",
                f"Unknown {label} '{value}'. Allowed: {', '.join(sorted(allowed))}.",
                400,
            )

    scores = _latest_score_subquery()
    tech = _latest_tech_subquery()
    query = _base_query(scores, tech)

    if search:
        needle = f"%{search.lower()}%"
        query = query.where(
            or_(func.lower(Asset.symbol).like(needle), func.lower(Asset.name).like(needle))
        )
    if min_market_cap is not None:
        query = query.where(MarketTicker.market_cap >= min_market_cap)
    if max_market_cap is not None:
        query = query.where(MarketTicker.market_cap <= max_market_cap)
    if min_volume is not None:
        query = query.where(MarketTicker.volume_24h >= min_volume)
    if min_volume_mcap_ratio is not None:
        query = query.where(
            MarketTicker.volume_market_cap_ratio >= min_volume_mcap_ratio
        )
    if watchlist_only:
        query = query.where(WatchlistItem.id.is_not(None))
    if exclude_low_liquidity:
        query = query.where(
            MarketTicker.volume_24h >= settings.liquidity.min_volume_24h_usd
        )
    if hide_stablecoins:
        query = query.where(Asset.asset_class != "stablecoin")
    if hide_stale:
        query = query.where(MarketTicker.volume_data_stale.is_(False))
    if major_exchange_only:
        canonical_exists = (
            select(AssetProviderMapping.id)
            .where(
                AssetProviderMapping.asset_id == Asset.id,
                AssetProviderMapping.provider == "ccxt_canonical",
                AssetProviderMapping.exchange.is_not(None),
            )
            .exists()
        )
        query = query.where(canonical_exists)
    if status is not None:
        query = query.where(scores.c.status == status)
    if min_overall_score is not None:
        query = query.where(scores.c.overall_score >= min_overall_score)
    if max_overall_score is not None:
        query = query.where(scores.c.overall_score <= max_overall_score)
    if min_liquidity_score is not None:
        query = query.where(scores.c.liquidity_score >= min_liquidity_score)
    if max_liquidity_score is not None:
        query = query.where(scores.c.liquidity_score <= max_liquidity_score)
    if min_risk_score is not None:
        query = query.where(scores.c.risk_score >= min_risk_score)
    if max_risk_score is not None:
        query = query.where(scores.c.risk_score <= max_risk_score)
    if min_technical_score is not None:
        query = query.where(tech.c.technical_score >= min_technical_score)
    if max_technical_score is not None:
        query = query.where(tech.c.technical_score <= max_technical_score)
    if trend is not None:
        query = query.where(tech.c.trend_state == trend)
    if momentum is not None:
        query = query.where(tech.c.momentum_state == momentum)
    if volume_state is not None:
        query = query.where(tech.c.volume_state == volume_state)

    news_cutoff = datetime.now(UTC) - timedelta(days=7)
    if has_recent_news or high_impact_news_only:
        news_exists = select(NewsEventAsset.event_id).join(
            NewsEvent, NewsEvent.id == NewsEventAsset.event_id
        ).where(
            NewsEventAsset.asset_id == Asset.id,
            NewsEvent.last_seen_at >= news_cutoff,
        )
        if high_impact_news_only:
            news_exists = news_exists.where(NewsEvent.impact_score >= 65)
        query = query.where(news_exists.exists())

    count_query = select(func.count()).select_from(query.subquery())
    total = (await session.execute(count_query)).scalar_one()

    if sort == "symbol":
        column = Asset.symbol
    elif sort == "price":
        column = MarketTicker.price_usd
    elif sort in _SCORE_SORTS:
        column = scores.c[sort]
    elif sort in _TECH_SORTS:
        column = tech.c[sort]
    else:
        column = getattr(MarketTicker, sort)
    ordered = column.desc() if order == "desc" else column.asc()
    query = query.order_by(ordered.nulls_last(), Asset.market_cap.desc().nulls_last())
    query = query.limit(min(limit, 200)).offset(offset)

    result = await session.execute(query)

    # Recent-news flags for the returned page only (cheap)
    news_map = {
        r[0]
        for r in (
            await session.execute(
                select(NewsEventAsset.asset_id)
                .join(NewsEvent, NewsEvent.id == NewsEventAsset.event_id)
                .where(NewsEvent.last_seen_at >= news_cutoff)
            )
        ).all()
    }

    rows = []
    for row in result.mappings().all():
        asset: Asset = row[Asset]
        ticker: MarketTicker = row[MarketTicker]
        rows.append(
            _row_to_screener(
                settings, asset, ticker, row["watch_id"], row,
                has_recent_news=asset.id in news_map,
            )
        )
    return ScreenerOut(rows=rows, total=total)


async def _current_regime(session: AsyncSession) -> str:
    from app.services.regime_service import latest_regime

    snapshot = await latest_regime(session)
    return snapshot.regime if snapshot else "unavailable"


async def overview(session: AsyncSession, settings: Settings) -> MarketOverviewOut:
    latest = _latest_ticker_subquery()
    query = (
        select(Asset, MarketTicker)
        .join(latest, latest.c.asset_id == Asset.id)
        .join(
            MarketTicker,
            and_(
                MarketTicker.asset_id == latest.c.asset_id,
                MarketTicker.created_at == latest.c.max_created,
            ),
        )
        .where(Asset.is_active.is_(True))
    )
    result = (await session.execute(query)).all()
    if not result:
        return MarketOverviewOut(
        market_regime=await _current_regime(session),assets_tracked=0)

    total_mcap = 0.0
    total_volume = 0.0
    btc_mcap: float | None = None
    movers: list[tuple[Asset, MarketTicker]] = []
    last_sync: str | None = None
    for asset, ticker in result:
        if ticker.market_cap is not None:
            total_mcap += float(ticker.market_cap)
            if asset.symbol.upper() == "BTC":
                btc_mcap = float(ticker.market_cap)
        if ticker.volume_24h is not None:
            total_volume += float(ticker.volume_24h)
        if ticker.price_change_24h is not None:
            movers.append((asset, ticker))
        if ticker.created_at is not None:
            stamp = ticker.created_at.isoformat()
            last_sync = stamp if last_sync is None or stamp > last_sync else last_sync

    movers.sort(key=lambda item: float(item[1].price_change_24h), reverse=True)

    def to_mover(pair: tuple[Asset, MarketTicker]) -> MoverOut:
        asset, ticker = pair
        return MoverOut(
            symbol=asset.symbol,
            name=asset.name,
            price=float(ticker.price_usd) if ticker.price_usd is not None else None,
            price_change_24h=float(ticker.price_change_24h),
        )

    return MarketOverviewOut(
        market_regime=await _current_regime(session),
        total_market_cap=total_mcap or None,
        total_volume_24h=total_volume or None,
        btc_dominance=(btc_mcap / total_mcap * 100) if btc_mcap and total_mcap else None,
        assets_tracked=len(result),
        top_gainers=[to_mover(m) for m in movers[:5]],
        top_losers=[to_mover(m) for m in list(reversed(movers))[:5]],
        last_sync=last_sync,
    )


def _asset_out(asset: Asset) -> AssetOut:
    return AssetOut(
        id=str(asset.id),
        symbol=asset.symbol,
        name=asset.name,
        coingecko_id=asset.coingecko_id,
        category=asset.category,
        market_cap_rank=asset.market_cap_rank,
        market_cap=float(asset.market_cap) if asset.market_cap is not None else None,
        fdv=float(asset.fdv) if asset.fdv is not None else None,
        circulating_supply=(
            float(asset.circulating_supply) if asset.circulating_supply is not None else None
        ),
        total_supply=float(asset.total_supply) if asset.total_supply is not None else None,
        max_supply=float(asset.max_supply) if asset.max_supply is not None else None,
        image_url=asset.image_url,
        homepage_url=asset.homepage_url,
        is_active=asset.is_active,
    )


async def list_assets(
    session: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
) -> AssetListOut:
    query = select(Asset).where(Asset.is_active.is_(True))
    if search:
        needle = f"%{search.lower()}%"
        query = query.where(
            or_(func.lower(Asset.symbol).like(needle), func.lower(Asset.name).like(needle))
        )
    total = (
        await session.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()
    query = (
        query.order_by(Asset.market_cap.desc().nulls_last())
        .limit(min(limit, 200))
        .offset(offset)
    )
    assets = (await session.execute(query)).scalars().all()
    return AssetListOut(rows=[_asset_out(a) for a in assets], total=total)


async def get_asset_by_symbol(session: AsyncSession, symbol: str) -> Asset:
    result = await session.execute(
        select(Asset)
        .where(func.lower(Asset.symbol) == symbol.lower(), Asset.is_active.is_(True))
        .order_by(Asset.market_cap.desc().nulls_last())
        .limit(1)
    )
    asset = result.scalar_one_or_none()
    if asset is None:
        raise APIError("asset_not_found", f"Unknown asset '{symbol}'.", 404)
    return asset


async def asset_detail(
    session: AsyncSession, settings: Settings, symbol: str
) -> AssetDetailOut:
    asset = await get_asset_by_symbol(session, symbol)

    ticker_row = (
        await session.execute(
            select(MarketTicker)
            .where(MarketTicker.asset_id == asset.id)
            .order_by(MarketTicker.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    mapping = (
        await session.execute(
            select(AssetProviderMapping).where(
                AssetProviderMapping.asset_id == asset.id,
                AssetProviderMapping.provider == "ccxt_canonical",
            )
        )
    ).scalar_one_or_none()

    watch = (
        await session.execute(
            select(WatchlistItem.id).where(WatchlistItem.asset_id == asset.id)
        )
    ).scalar_one_or_none()

    ticker_out: TickerOut | None = None
    risk_flags: list[str] = []
    if ticker_row is not None:
        ticker_out = TickerOut(
            price_usd=float(ticker_row.price_usd) if ticker_row.price_usd is not None else None,
            market_cap=float(ticker_row.market_cap) if ticker_row.market_cap is not None else None,
            fdv=float(ticker_row.fdv) if ticker_row.fdv is not None else None,
            volume_24h=float(ticker_row.volume_24h) if ticker_row.volume_24h is not None else None,
            price_change_1h=(
                float(ticker_row.price_change_1h)
                if ticker_row.price_change_1h is not None
                else None
            ),
            price_change_24h=(
                float(ticker_row.price_change_24h)
                if ticker_row.price_change_24h is not None
                else None
            ),
            price_change_7d=(
                float(ticker_row.price_change_7d)
                if ticker_row.price_change_7d is not None
                else None
            ),
            volume_market_cap_ratio=(
                float(ticker_row.volume_market_cap_ratio)
                if ticker_row.volume_market_cap_ratio is not None
                else None
            ),
            volume_fdv_ratio=(
                float(ticker_row.volume_fdv_ratio)
                if ticker_row.volume_fdv_ratio is not None
                else None
            ),
            volume_data_stale=ticker_row.volume_data_stale,
            source_timestamp=ticker_row.source_timestamp,
            created_at=ticker_row.created_at,
        )
        risk_flags = compute_risk_flags(
            settings,
            volume_24h=ticker_row.volume_24h,
            market_cap=ticker_row.market_cap,
            volume_data_stale=ticker_row.volume_data_stale,
        )

    canonical = None
    if mapping is not None and mapping.exchange and mapping.provider_symbol:
        canonical = CanonicalSourceOut(exchange=mapping.exchange, pair=mapping.provider_symbol)

    from app.models.asset_score import AssetScore

    score_row = (
        await session.execute(
            select(AssetScore)
            .where(AssetScore.asset_id == asset.id)
            .order_by(AssetScore.timestamp.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    return AssetDetailOut(
        asset=_asset_out(asset),
        ticker=ticker_out,
        canonical_source=canonical,
        in_watchlist=watch is not None,
        risk_flags=risk_flags,
        status=score_row.status if score_row else None,
        main_reason=score_row.main_reason if score_row else None,
    )
