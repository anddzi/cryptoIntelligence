from __future__ import annotations

import pytest
from cryptography.fernet import Fernet

from app.core.secrets import MASK_PREFIX, SecretCipher, SecretCipherError, mask_secret


def test_encrypt_decrypt_roundtrip() -> None:
    cipher = SecretCipher(Fernet.generate_key().decode())
    values = {"api_key": "cg-super-secret-1234"}
    token = cipher.encrypt_mapping(values)
    assert "cg-super-secret-1234" not in token
    assert cipher.decrypt_mapping(token) == values


def test_multi_field_roundtrip() -> None:
    cipher = SecretCipher(Fernet.generate_key().decode())
    values = {"bearer_token": "b" * 30, "api_key": "k" * 20, "api_secret": "s" * 25}
    assert cipher.decrypt_mapping(cipher.encrypt_mapping(values)) == values


def test_wrong_key_fails() -> None:
    token = SecretCipher(Fernet.generate_key().decode()).encrypt_mapping({"a": "b"})
    other = SecretCipher(Fernet.generate_key().decode())
    with pytest.raises(SecretCipherError):
        other.decrypt_mapping(token)


def test_mask_formats() -> None:
    assert mask_secret("sk-ant-abcdefgh-A1b2") == MASK_PREFIX + "A1b2"
    assert mask_secret("short") == MASK_PREFIX  # too short to show a suffix
    assert mask_secret("") == ""
