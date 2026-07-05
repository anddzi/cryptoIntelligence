from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.integrations.base import IntegrationStatus, RateLimitStatus


class IntegrationOut(BaseModel):
    provider: str
    display_name: str
    why_needed: str
    required_for_mvp: bool
    deferred: bool
    tier: str
    secret_fields: list[str]
    enabled: bool
    status: IntegrationStatus
    has_key: bool
    masked_key: str | None = None
    last_successful_sync: datetime | None = None
    last_error: str | None = None


class KeySaveIn(BaseModel):
    """Either ``key`` (single-secret providers) or ``values`` (multi-field
    providers such as X/Twitter or SMTP)."""

    key: str | None = Field(default=None, min_length=1, max_length=4096)
    values: dict[str, str] | None = None


class KeySaveOut(BaseModel):
    provider: str
    status: str = "saved"
    masked_key: str


class ProviderPatchIn(BaseModel):
    enabled: bool | None = None
    config: dict[str, Any] | None = None


class IntegrationTestOut(BaseModel):
    provider: str
    ok: bool
    status: IntegrationStatus
    message: str
    rate_limit: RateLimitStatus | None = None
