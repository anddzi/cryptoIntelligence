"""Common integration provider contract.

Every external provider (Phase 2+) implements ``IntegrationProvider``.
Phase 1 ships stub implementations so the whole integrations API surface is
real and testable without external calls.

The graceful-degradation contract: NO code path may raise on a missing key —
the correct behavior is always status propagation.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class IntegrationStatus(StrEnum):
    CONNECTED = "connected"
    MISSING_KEY = "missing_key"
    DISABLED = "disabled"
    ERROR = "error"
    RATE_LIMITED = "rate_limited"
    DEGRADED = "degraded"
    NOT_CONFIGURED = "not_configured"


class RateLimitStatus(BaseModel):
    remaining: int | None = None
    reset_at: datetime | None = None


class IntegrationTestResult(BaseModel):
    ok: bool
    status: IntegrationStatus
    message: str
    rate_limit: RateLimitStatus | None = None


class IntegrationProvider(ABC):
    provider_name: str
    required_for_mvp: bool
    secret_fields: list[str]

    @abstractmethod
    async def test_connection(self) -> IntegrationTestResult: ...

    async def get_rate_limit_status(self) -> RateLimitStatus | None:
        return None

    async def is_enabled(self) -> bool:
        return True


# Statuses that reflect an actual observed outcome (a test or sync happened).
_OBSERVED_STATUSES = {
    IntegrationStatus.CONNECTED,
    IntegrationStatus.ERROR,
    IntegrationStatus.RATE_LIMITED,
    IntegrationStatus.DEGRADED,
}


def derive_status(
    *,
    enabled: bool,
    requires_secret: bool,
    has_secret: bool,
    last_status: IntegrationStatus | None,
) -> IntegrationStatus:
    """Single source of truth for provider status. Pure and unit-testable;
    reused by workers in later phases."""
    if not enabled:
        return IntegrationStatus.DISABLED
    if requires_secret and not has_secret:
        return IntegrationStatus.MISSING_KEY
    if last_status in _OBSERVED_STATUSES:
        return last_status
    return IntegrationStatus.NOT_CONFIGURED
