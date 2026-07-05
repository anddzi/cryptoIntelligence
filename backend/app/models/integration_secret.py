from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin


class IntegrationSecret(TimestampMixin, Base):
    """Encrypted provider secrets.

    ``encrypted_secret`` holds ``{"ciphertext": "<fernet token>"}`` where the
    token decrypts to a JSON mapping of secret fields. No plaintext column
    exists. Deleting a key is a hard row delete (no deleted-key history).
    """

    __tablename__ = "integration_secrets"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    encrypted_secret: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    key_version: Mapped[str] = mapped_column(String(16), default="v1", nullable=False)
