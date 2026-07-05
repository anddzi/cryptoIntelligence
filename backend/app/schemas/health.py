from __future__ import annotations

from pydantic import BaseModel


class HealthOut(BaseModel):
    """Deliberately minimal: liveness + version only. No provider names,
    no counts, no configuration detail (endpoint is unauthenticated)."""

    status: str
    database: str
    redis: str
    version: str
