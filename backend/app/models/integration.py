from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin


class Integration(TimestampMixin, Base):
    """Provider state and non-secret configuration. Secrets live in
    ``integration_secrets`` only."""

    __tablename__ = "integrations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="not_configured", nullable=False)
    has_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    masked_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_successful_sync: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    rate_limit_status: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    non_secret_config: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
