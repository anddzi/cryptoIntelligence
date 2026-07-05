"""Encrypted secret storage helpers (Fernet) and key masking.

Secrets are stored as an encrypted JSON mapping so multi-field providers
(e.g. X/Twitter's three keys, SMTP) use the same mechanism as single-key
providers.
"""

from __future__ import annotations

import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings

MASK_PREFIX = "\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022"  # ••••••••


class SecretCipherError(Exception):
    pass


class SecretCipher:
    def __init__(self, key: str) -> None:
        try:
            self._fernet = Fernet(key.encode())
        except Exception as exc:  # pragma: no cover - validated at startup
            raise SecretCipherError("Invalid Fernet encryption key.") from exc

    def encrypt_mapping(self, values: dict[str, str]) -> str:
        return self._fernet.encrypt(json.dumps(values).encode()).decode()

    def decrypt_mapping(self, ciphertext: str) -> dict[str, str]:
        try:
            raw = self._fernet.decrypt(ciphertext.encode())
        except InvalidToken as exc:
            raise SecretCipherError(
                "Could not decrypt stored secret (wrong SECRET_ENCRYPTION_KEY?)."
            ) from exc
        decoded: dict[str, str] = json.loads(raw)
        return decoded


def get_cipher(settings: Settings) -> SecretCipher:
    key = settings.security.secret_encryption_key
    if key is None:  # pragma: no cover - validated at startup
        raise SecretCipherError("SECRET_ENCRYPTION_KEY is not configured.")
    return SecretCipher(key.get_secret_value())


def mask_secret(value: str) -> str:
    """Masked form shown in UI/API: ``••••••••`` + last 4 chars (if long enough).

    Full keys are never returned after saving.
    """
    if not value:
        return ""
    suffix = value[-4:] if len(value) >= 8 else ""
    return MASK_PREFIX + suffix
