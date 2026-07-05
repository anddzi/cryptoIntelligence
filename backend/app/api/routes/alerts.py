from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import require_auth
from app.schemas.alert import AlertCreateIn, AlertEventOut, AlertOut, AlertPatchIn
from app.services import alert_service
from app.services.market_service import get_asset_by_symbol

router = APIRouter(
    prefix="/api/alerts", tags=["alerts"], dependencies=[Depends(require_auth)]
)


@router.get("", response_model=list[AlertOut])
async def list_alerts(session: AsyncSession = Depends(get_db)) -> list[AlertOut]:
    return await alert_service.list_alerts(session)


@router.post("", response_model=AlertOut)
async def create_alert(
    payload: AlertCreateIn, session: AsyncSession = Depends(get_db)
) -> AlertOut:
    alert = await alert_service.create_alert(
        session,
        alert_type=payload.alert_type,
        symbol=payload.asset_symbol,
        condition=payload.condition,
        cooldown_minutes=payload.cooldown_minutes,
    )
    symbol = None
    if alert.asset_id and payload.asset_symbol:
        symbol = (await get_asset_by_symbol(session, payload.asset_symbol)).symbol
    return alert_service.alert_to_out(alert, symbol)


@router.patch("/{alert_id}", response_model=AlertOut)
async def update_alert(
    alert_id: str, payload: AlertPatchIn, session: AsyncSession = Depends(get_db)
) -> AlertOut:
    alert = await alert_service.update_alert(
        session,
        alert_id,
        enabled=payload.enabled,
        condition=payload.condition,
        cooldown_minutes=payload.cooldown_minutes,
    )
    return alert_service.alert_to_out(alert, None)


@router.delete("/{alert_id}", status_code=204, response_class=Response)
async def delete_alert(
    alert_id: str, session: AsyncSession = Depends(get_db)
) -> Response:
    await alert_service.delete_alert(session, alert_id)
    return Response(status_code=204)


@router.get("/events", response_model=list[AlertEventOut])
async def alert_events(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> list[AlertEventOut]:
    return await alert_service.list_events(session, limit=limit)
