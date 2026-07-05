from __future__ import annotations

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertEvent
from app.services import alert_service
from tests.test_scores_api import _seed_full


async def test_alert_crud(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)

    response = await client.post(
        "/api/alerts", headers=auth_headers,
        json={"alert_type": "nope"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_alert_type"

    response = await client.post(
        "/api/alerts", headers=auth_headers,
        json={"alert_type": "potential_setup", "asset_symbol": "btc"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["asset_symbol"] == "BTC"
    assert body["condition"]["min_overall_score"] == 70  # default merged
    alert_id = body["alert_id"]

    response = await client.patch(
        f"/api/alerts/{alert_id}", headers=auth_headers,
        json={"enabled": False, "cooldown_minutes": 5},
    )
    assert response.json()["enabled"] is False
    assert response.json()["cooldown_minutes"] == 5

    listing = (await client.get("/api/alerts", headers=auth_headers)).json()
    assert len(listing) == 1

    response = await client.delete(f"/api/alerts/{alert_id}", headers=auth_headers)
    assert response.status_code == 204
    assert (await client.get("/api/alerts", headers=auth_headers)).json() == []

    response = await client.delete(f"/api/alerts/{alert_id}", headers=auth_headers)
    assert response.status_code == 404


async def test_high_risk_pump_alert_triggers(
    client: AsyncClient, auth_headers: dict[str, str], session: AsyncSession
) -> None:
    await _seed_full(session)
    await alert_service.create_alert(
        session, alert_type="high_risk_pump", symbol=None,
        condition=None, cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] >= 1

    events = await alert_service.list_events(session)
    pump = next(e for e in events if "High Risk Pump" in e.title)
    assert pump.asset_symbol == "LLQ"
    assert pump.severity == "warning"
    # decision-support language only
    lowered = pump.message.lower()
    assert "buy" not in lowered and "sell" not in lowered

    api_events = (await client.get("/api/alerts/events", headers=auth_headers)).json()
    assert any("High Risk Pump" in e["title"] for e in api_events)


async def test_high_impact_news_alert(
    session: AsyncSession,
) -> None:
    await _seed_full(session)
    await alert_service.create_alert(
        session, alert_type="high_impact_news", symbol=None,
        condition={"min_impact": 70, "confirmed_only": True}, cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] >= 1
    events = await alert_service.list_events(session)
    assert any("listing" in e.title for e in events)


async def test_volume_spike_alert(session: AsyncSession) -> None:
    from datetime import UTC, datetime

    from app.models.technical import TechnicalIndicator
    from tests.test_technical_api import _btc_id

    await _seed_full(session)
    btc_id = await _btc_id(session)
    session.add(
        TechnicalIndicator(
            asset_id=btc_id, timeframe="4h",
            # Must be newer than every indicator row from calculate_all
            # (seeded candles extend to ~2026-07-07)
            timestamp=datetime(2026, 12, 1, tzinfo=UTC),
            volume_spike_ratio=3.4,
        )
    )
    await session.commit()

    await alert_service.create_alert(
        session, alert_type="volume_spike", symbol="btc",
        condition={"min_spike_ratio": 2.0, "timeframe": "4h"}, cooldown_minutes=60,
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] == 1
    events = await alert_service.list_events(session)
    assert "volume spike" in events[0].title
    assert "3.4x" in events[0].message


async def test_cooldown_prevents_spam(session: AsyncSession) -> None:
    await _seed_full(session)
    await alert_service.create_alert(
        session, alert_type="high_risk_pump", symbol=None,
        condition=None, cooldown_minutes=60,
    )
    first = await alert_service.evaluate_all(session)
    assert first["triggered"] >= 1
    second = await alert_service.evaluate_all(session)
    assert second["triggered"] == 0  # cooldown active

    # Expire the cooldown -> triggers again
    await session.execute(update(Alert).values(last_triggered_at=None))
    await session.commit()
    third = await alert_service.evaluate_all(session)
    assert third["triggered"] >= 1

    total_events = len((await session.execute(select(AlertEvent))).scalars().all())
    assert total_events == first["triggered"] + third["triggered"]


async def test_disabled_alert_not_evaluated(session: AsyncSession) -> None:
    await _seed_full(session)
    alert = await alert_service.create_alert(
        session, alert_type="high_risk_pump", symbol=None,
        condition=None, cooldown_minutes=0,
    )
    await alert_service.update_alert(
        session, str(alert.id), enabled=False, condition=None, cooldown_minutes=None
    )
    result = await alert_service.evaluate_all(session)
    assert result["triggered"] == 0
