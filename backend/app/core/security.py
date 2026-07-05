"""Single-token authentication.

* ``Authorization: Bearer <AUTH_TOKEN>`` on every protected route.
* Constant-time comparison.
* ``AUTH_ENABLED=false`` is honored only when ``APP_ENV=development``
  (enforced in config validation; double-checked here).
* ``GET /api/health`` is deliberately the only unauthenticated route.
"""

from __future__ import annotations

import logging
import secrets as pysecrets

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import APIError

logger = logging.getLogger(__name__)


async def require_auth(request: Request) -> None:
    settings = get_settings()

    if not settings.auth.auth_enabled and settings.app.is_development:
        return

    expected = (
        settings.auth.auth_token.get_secret_value()
        if settings.auth.auth_token is not None
        else ""
    )

    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    token = token.strip()

    if (
        scheme.lower() != "bearer"
        or not token
        or not expected
        or not pysecrets.compare_digest(token, expected)
    ):
        client_host = request.client.host if request.client else "unknown"
        # Never log the presented token.
        logger.warning("Authentication failed for client %s", client_host)
        raise APIError(
            code="unauthorized",
            message="Missing or invalid authentication token.",
            status_code=401,
        )
