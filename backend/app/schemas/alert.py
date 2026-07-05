from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AlertCreateIn(BaseModel):
    alert_type: str
    asset_symbol: str | None = Field(default=None, max_length=32)
    condition: dict[str, Any] | None = None
    cooldown_minutes: int = Field(default=60, ge=0, le=10080)


class AlertPatchIn(BaseModel):
    enabled: bool | None = None
    condition: dict[str, Any] | None = None
    cooldown_minutes: int | None = Field(default=None, ge=0, le=10080)


class AlertOut(BaseModel):
    alert_id: str
    asset_symbol: str | None = None
    alert_type: str
    condition: dict[str, Any]
    enabled: bool
    cooldown_minutes: int
    last_triggered_at: datetime | None = None
    created_at: datetime | None = None


class AlertEventOut(BaseModel):
    event_id: str
    alert_id: str | None = None
    asset_symbol: str | None = None
    triggered_at: datetime
    title: str
    message: str
    severity: str
