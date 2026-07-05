from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_redis
from app.core.config import Settings, get_settings
from app.core.security import require_auth
from app.schemas.ai import AnalysisRecordOut, DeepAnalysisRequest, DeepAnalysisResponse
from app.services import ai_service

router = APIRouter(prefix="/api/ai", tags=["ai"], dependencies=[Depends(require_auth)])


@router.post("/deep-analysis", response_model=DeepAnalysisResponse)
async def deep_analysis(
    payload: DeepAnalysisRequest,
    session: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> DeepAnalysisResponse:
    result = await ai_service.deep_analysis(
        session,
        redis_client,
        settings,
        symbol=payload.symbol,
        time_horizon=payload.time_horizon,
        force_refresh=payload.force_refresh,
    )
    return DeepAnalysisResponse(**result)


@router.get("/analyses/{analysis_id}", response_model=AnalysisRecordOut)
async def get_analysis(
    analysis_id: str, session: AsyncSession = Depends(get_db)
) -> AnalysisRecordOut:
    row = await ai_service.get_analysis(session, analysis_id)
    return AnalysisRecordOut(
        analysis_id=str(row.id),
        asset_id=str(row.asset_id) if row.asset_id else None,
        analysis_type=row.analysis_type,
        model=row.model,
        status=row.status,
        created_at=row.created_at,
        expires_at=row.expires_at,
        output=row.output_json,
        error_message=row.error_message,
    )


@router.get("/usage")
async def usage(
    session: AsyncSession = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    return await ai_service.usage_stats(session, redis_client, settings)
