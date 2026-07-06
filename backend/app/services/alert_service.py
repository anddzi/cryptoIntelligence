"""Alerts Engine (Phase 9) — in-app delivery only in MVP v1.

Alert messages use decision-support language exclusively; templates never
contain buy/sell instructions.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import APIError
from app.models.alert import Alert, AlertEvent
from app.models.asset import Asset
from app.models.news import NewsEvent, NewsEventAsset
from app.models.technical import TechnicalIndicator
from app.schemas.alert import AlertEventOut, AlertOut
from app.services.market_service import get_asset_by_symbol
from app.services.scoring_service import latest_score_rows

ALERT_TYPES = {
    "potential_setup",
    "high_impact_news",
    "volume_spike",
    "high_risk_pump",
    "status_change",
    "technical_threshold",
    "liquidity_risk",
}

LIQUIDITY_FLAGS = {"low_liquidity", "low_volume_mcap_ratio", "volume_data_stale"}


def _default_condition(alert_type: str) -> dict[str, Any]:
    return {
        "potential_setup": {"min_overall_score": 70},
        "high_impact_news": {"min_impact": 70, "confirmed_only": False},
        "volume_spike": {"min_spike_ratio": 2.0, "timeframe": "4h"},
        "high_risk_pump": {},
        "status_change": {
            "statuses": ["Potential Setup", "High Risk"],
            "watchlist_only": True,
        },
        "technical_threshold": {"min_technical_score": 75, "timeframe": "4h"},
        "liquidity_risk": {},
    }[alert_type]


async def create_alert(
    session: AsyncSession,
    *,
    alert_type: str,
    symbol: str | None,
    condition: dict[str, Any] | None,
    cooldown_minutes: int,
) -> Alert:
    if alert_type not in ALERT_TYPES:
        raise APIError(
            "invalid_alert_type",
            f"Unknown alert type '{alert_type}'. "
            f"Allowed: {', '.join(sorted(ALERT_TYPES))}.",
            400,
        )
    asset_id: uuid.UUID | None = None
    if symbol:
        asset_id = (await get_asset_by_symbol(session, symbol)).id
    merged = {**_default_condition(alert_type), **(condition or {})}
    alert = Alert(
        asset_id=asset_id,
        alert_type=alert_type,
        condition=merged,
        cooldown_minutes=max(0, cooldown_minutes),
    )
    session.add(alert)
    await session.commit()
    return alert


async def update_alert(
    session: AsyncSession,
    alert_id: str,
    *,
    enabled: bool | None,
    condition: dict[str, Any] | None,
    cooldown_minutes: int | None,
) -> Alert:
    alert = await _get(session, alert_id)
    if enabled is not None:
        alert.enabled = enabled
    if condition is not None:
        alert.condition = {**alert.condition, **condition}
    if cooldown_minutes is not None:
        alert.cooldown_minutes = max(0, cooldown_minutes)
    await session.commit()
    return alert


async def delete_alert(session: AsyncSession, alert_id: str) -> None:
    alert = await _get(session, alert_id)
    await session.delete(alert)
    await session.commit()


async def _get(session: AsyncSession, alert_id: str) -> Alert:
    try:
        parsed = uuid.UUID(alert_id)
    except ValueError as exc:
        raise APIError("invalid_alert_id", "alert_id must be a UUID.", 400) from exc
    alert = (
        await session.execute(select(Alert).where(Alert.id == parsed))
    ).scalar_one_or_none()
    if alert is None:
        raise APIError("alert_not_found", "Unknown alert rule.", 404)
    return alert


async def _symbols(session: AsyncSession) -> dict[uuid.UUID, str]:
    rows = (await session.execute(select(Asset.id, Asset.symbol))).all()
    return {r[0]: r[1] for r in rows}


def _off_cooldown(alert: Alert, now: datetime) -> bool:
    if alert.last_triggered_at is None:
        return True
    last = alert.last_triggered_at
    if last.tzinfo is None:  # SQLite in tests returns naive UTC
        last = last.replace(tzinfo=UTC)
    return now >= last + timedelta(minutes=alert.cooldown_minutes)


async def _last_two_scores(session: AsyncSession) -> dict[uuid.UUID, list[Any]]:
    from app.models.asset_score import AssetScore

    rows = (
        (
            await session.execute(
                select(AssetScore).order_by(
                    AssetScore.asset_id, AssetScore.timestamp.desc()
                )
            )
        )
        .scalars()
        .all()
    )
    grouped: dict[uuid.UUID, list[Any]] = {}
    for row in rows:
        bucket = grouped.setdefault(row.asset_id, [])
        if len(bucket) < 2:
            bucket.append(row)
    return grouped


async def evaluate_all(session: AsyncSession) -> dict[str, int]:
    now = datetime.now(UTC)
    alerts = (
        (await session.execute(select(Alert).where(Alert.enabled.is_(True))))
        .scalars()
        .all()
    )
    if not alerts:
        return {"records_processed": 0, "triggered": 0, "evaluated": 0}

    scores = await latest_score_rows(session)
    symbols = await _symbols(session)
    triggered = 0

    for alert in alerts:
        if not _off_cooldown(alert, now):
            continue
        events = await _evaluate_one(session, alert, scores, symbols, now)
        for title, message, severity, asset_id, payload in events:
            session.add(
                AlertEvent(
                    alert_id=alert.id,
                    asset_id=asset_id,
                    title=title,
                    message=message,
                    severity=severity,
                    payload=payload,
                )
            )
            triggered += 1
        if events:
            alert.last_triggered_at = now

    await session.commit()
    return {
        "records_processed": triggered,
        "triggered": triggered,
        "evaluated": len(alerts),
    }


async def _evaluate_one(
    session: AsyncSession,
    alert: Alert,
    scores: dict[uuid.UUID, Any],
    symbols: dict[uuid.UUID, str],
    now: datetime,
) -> list[tuple[str, str, str, uuid.UUID | None, dict[str, Any]]]:
    condition = alert.condition or {}
    out: list[tuple[str, str, str, uuid.UUID | None, dict[str, Any]]] = []

    def scoped(asset_id: uuid.UUID) -> bool:
        return alert.asset_id is None or alert.asset_id == asset_id

    if alert.alert_type == "potential_setup":
        min_overall = int(condition.get("min_overall_score", 70))
        for asset_id, row in scores.items():
            if not scoped(asset_id):
                continue
            if row.status == "Potential Setup" and (row.overall_score or 0) >= min_overall:
                symbol = symbols.get(asset_id, "?")
                out.append((
                    f"{symbol} entered Potential Setup (Experimental)",
                    f"{symbol} is a Potential Setup: overall {row.overall_score}, "
                    f"confidence {row.confidence_score}. "
                    f"Required confirmation: {'; '.join(row.required_confirmation) or '—'}. "
                    "Experimental / Needs Validation — decision support, not a trade instruction.",
                    "info",
                    asset_id,
                    {"overall_score": row.overall_score, "status": row.status},
                ))

    elif alert.alert_type == "high_risk_pump":
        for asset_id, row in scores.items():
            if not scoped(asset_id):
                continue
            if "high_risk_pump" in (row.risk_flags or []):
                symbol = symbols.get(asset_id, "?")
                out.append((
                    f"{symbol}: High Risk Pump detected",
                    f"{symbol} pumped on poor volume quality (risk score "
                    f"{row.risk_score}). Chasing is dangerous; liquidity caps "
                    "prevent this from ever being labeled a setup.",
                    "warning",
                    asset_id,
                    {"risk_score": row.risk_score, "risk_flags": list(row.risk_flags)},
                ))

    elif alert.alert_type == "high_impact_news":
        min_impact = int(condition.get("min_impact", 70))
        confirmed_only = bool(condition.get("confirmed_only", False))
        window_start = now - timedelta(minutes=max(alert.cooldown_minutes, 60))
        query = select(NewsEvent).where(
            NewsEvent.impact_score >= min_impact,
            NewsEvent.last_seen_at >= window_start,
        )
        if confirmed_only:
            query = query.where(NewsEvent.is_confirmed.is_(True))
        events = (await session.execute(query)).scalars().all()
        for event in events:
            linked = (
                await session.execute(
                    select(NewsEventAsset.asset_id).where(
                        NewsEventAsset.event_id == event.id
                    )
                )
            ).scalars().all()
            if alert.asset_id is not None and alert.asset_id not in linked:
                continue
            state = "confirmed" if event.is_confirmed else (
                "rumor" if event.is_rumor else "unconfirmed"
            )
            out.append((
                f"High impact news ({event.event_type}): {event.title[:80]}",
                f"Impact {event.impact_score}, confidence {event.confidence_score}, "
                f"{state}, {event.sources_count} source(s). "
                "Verify official sources before acting.",
                "warning" if event.sentiment == "bearish" else "info",
                linked[0] if len(linked) == 1 else alert.asset_id,
                {"event_id": str(event.id), "impact": event.impact_score},
            ))

    elif alert.alert_type == "volume_spike":
        min_ratio = float(condition.get("min_spike_ratio", 2.0))
        timeframe = str(condition.get("timeframe", "4h"))
        latest = (
            select(
                TechnicalIndicator.asset_id.label("asset_id"),
                TechnicalIndicator.volume_spike_ratio,
                TechnicalIndicator.timestamp,
            )
            .where(TechnicalIndicator.timeframe == timeframe)
            .order_by(TechnicalIndicator.timestamp.desc())
        )
        rows = (await session.execute(latest)).all()
        seen: set[uuid.UUID] = set()
        for asset_id, ratio, _ts in rows:
            if asset_id in seen:
                continue
            seen.add(asset_id)
            if not scoped(asset_id) or ratio is None:
                continue
            if float(ratio) >= min_ratio:
                symbol = symbols.get(asset_id, "?")
                out.append((
                    f"{symbol}: volume spike on {timeframe}",
                    f"{symbol} volume is {float(ratio):.1f}x its 20-period average "
                    f"on {timeframe}. Check whether price and news confirm before "
                    "drawing conclusions.",
                    "info",
                    asset_id,
                    {"spike_ratio": float(ratio), "timeframe": timeframe},
                ))

    elif alert.alert_type == "status_change":
        allowed = set(condition.get("statuses") or [])
        watchlist_only = bool(condition.get("watchlist_only", True))
        watch_ids: set[uuid.UUID] = set()
        if watchlist_only:
            from app.models.watchlist_item import WatchlistItem

            watch_ids = set(
                (await session.execute(select(WatchlistItem.asset_id))).scalars().all()
            )
        last_two = await _last_two_scores(session)
        for asset_id, pair in last_two.items():
            if not scoped(asset_id):
                continue
            if watchlist_only and asset_id not in watch_ids:
                continue
            if len(pair) < 2:
                continue
            latest, previous = pair
            if latest.status == previous.status:
                continue
            if allowed and latest.status not in allowed:
                continue
            symbol = symbols.get(asset_id, "?")
            severity = "warning" if latest.status in {"High Risk", "Avoid"} else "info"
            out.append((
                f"{symbol} status changed: {previous.status} → {latest.status}",
                f"{symbol} moved from {previous.status} to {latest.status}. "
                f"{latest.main_reason or ''} Review the coin page before drawing "
                "conclusions — this is decision support, not an instruction.",
                severity,
                asset_id,
                {"from_status": previous.status, "to_status": latest.status},
            ))

    elif alert.alert_type == "technical_threshold":
        min_score = int(condition.get("min_technical_score", 75))
        timeframe = str(condition.get("timeframe", "4h"))
        from app.models.technical import TechnicalScore

        rows2 = (
            await session.execute(
                select(
                    TechnicalScore.asset_id,
                    TechnicalScore.technical_score,
                    TechnicalScore.timestamp,
                )
                .where(TechnicalScore.timeframe == timeframe)
                .order_by(TechnicalScore.timestamp.desc())
            )
        ).all()
        seen2: set[uuid.UUID] = set()
        for asset_id, score_value, _ts in rows2:
            if asset_id in seen2:
                continue
            seen2.add(asset_id)
            if not scoped(asset_id) or score_value is None:
                continue
            if int(score_value) >= min_score:
                symbol = symbols.get(asset_id, "?")
                out.append((
                    f"{symbol}: technical score {score_value} on {timeframe}",
                    f"{symbol} technical score reached {score_value} (threshold "
                    f"{min_score}) on {timeframe}. Check volume and liquidity "
                    "before treating this as meaningful.",
                    "info",
                    asset_id,
                    {"technical_score": int(score_value), "timeframe": timeframe},
                ))

    elif alert.alert_type == "liquidity_risk":
        for asset_id, row in scores.items():
            if not scoped(asset_id):
                continue
            flags = set(row.risk_flags or []) & LIQUIDITY_FLAGS
            if flags:
                symbol = symbols.get(asset_id, "?")
                out.append((
                    f"{symbol}: liquidity risk detected",
                    f"{symbol} shows liquidity warnings ({', '.join(sorted(flags))}). "
                    "Thin liquidity means the price can move sharply on small "
                    "orders and exits can be costly.",
                    "warning",
                    asset_id,
                    {"liquidity_flags": sorted(flags), "risk_score": row.risk_score},
                ))

    return out


def alert_to_out(alert: Alert, symbol: str | None) -> AlertOut:
    return AlertOut(
        alert_id=str(alert.id),
        asset_symbol=symbol,
        alert_type=alert.alert_type,
        condition=dict(alert.condition),
        enabled=alert.enabled,
        cooldown_minutes=alert.cooldown_minutes,
        last_triggered_at=alert.last_triggered_at,
        created_at=alert.created_at,
    )


async def list_alerts(session: AsyncSession) -> list[AlertOut]:
    alerts = (
        (await session.execute(select(Alert).order_by(Alert.created_at.desc())))
        .scalars()
        .all()
    )
    symbols = await _symbols(session)
    return [
        alert_to_out(a, symbols.get(a.asset_id) if a.asset_id else None)
        for a in alerts
    ]


async def list_events(
    session: AsyncSession, limit: int = 50
) -> list[AlertEventOut]:
    rows = (
        (
            await session.execute(
                select(AlertEvent)
                .order_by(AlertEvent.triggered_at.desc())
                .limit(min(limit, 200))
            )
        )
        .scalars()
        .all()
    )
    symbols = await _symbols(session)
    return [
        AlertEventOut(
            event_id=str(r.id),
            alert_id=str(r.alert_id) if r.alert_id else None,
            asset_symbol=symbols.get(r.asset_id) if r.asset_id else None,
            triggered_at=r.triggered_at,
            title=r.title,
            message=r.message,
            severity=r.severity,
        )
        for r in rows
    ]
