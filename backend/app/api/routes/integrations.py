"""Integrations API. Entire router is behind ``require_auth``.

No endpoint ever returns a stored secret — only ``has_key`` and a masked
suffix.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.config import Settings, get_settings
from app.core.security import require_auth
from app.schemas.integration import (
    IntegrationOut,
    IntegrationTestOut,
    KeySaveIn,
    KeySaveOut,
    ProviderPatchIn,
)
from app.services import integration_service

router = APIRouter(
    prefix="/api/integrations",
    tags=["integrations"],
    dependencies=[Depends(require_auth)],
)


@router.get("", response_model=list[IntegrationOut])
async def list_integrations(
    session: AsyncSession = Depends(get_db),
) -> list[IntegrationOut]:
    return await integration_service.list_integrations(session)


@router.post("/{provider}/key", response_model=KeySaveOut)
async def save_key(
    provider: str,
    payload: KeySaveIn,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KeySaveOut:
    name, masked = await integration_service.save_key(
        session, settings, provider, key=payload.key, values=payload.values
    )
    return KeySaveOut(provider=name, masked_key=masked)


@router.delete("/{provider}/key", status_code=204, response_class=Response)
async def delete_key(
    provider: str,
    session: AsyncSession = Depends(get_db),
) -> Response:
    await integration_service.delete_key(session, provider)
    return Response(status_code=204)


@router.patch("/{provider}", response_model=IntegrationOut)
async def update_provider(
    provider: str,
    payload: ProviderPatchIn,
    session: AsyncSession = Depends(get_db),
) -> IntegrationOut:
    return await integration_service.update_provider(
        session, provider, enabled=payload.enabled, config=payload.config
    )


@router.post("/{provider}/test", response_model=IntegrationTestOut)
async def test_provider(
    provider: str,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> IntegrationTestOut:
    result = await integration_service.test_provider(session, settings, provider)
    return IntegrationTestOut(
        provider=provider,
        ok=result.ok,
        status=result.status,
        message=result.message,
        rate_limit=result.rate_limit,
    )
