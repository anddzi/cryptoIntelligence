from __future__ import annotations

import pytest

from app.core.redactor import SecretRedactor


@pytest.fixture
def r() -> SecretRedactor:
    return SecretRedactor()


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("key is sk-ant-abc123XYZ here", "anthropic_key"),
        ("Authorization: Bearer abcdef1234567890", "bearer_token"),
        ("https://x.test/?api_key=supersecret&x=1", "api_key_param"),
        ("DATABASE_URL=postgresql://u:p@h/db", "database_url_env"),
        ("dsn postgresql://user:password@host:5432/db end", "postgres_dsn_with_password"),
        ("X_API_SECRET=abc", "x_api_secret"),
        ("COINGECKO_API_KEY=abc", "coingecko_key_env"),
        ("PRIVATE_KEY=abc", "private_key"),
        ("SEED_PHRASE: apple banana", "seed_phrase"),
        ("token " + "A1b2C3" * 8 + " end", "high_entropy_token"),
    ],
)
def test_patterns_detected(r: SecretRedactor, text: str, category: str) -> None:
    assert category in r.scan(text)
    redacted = r.redact(text)
    assert f"[REDACTED:{category}]" in redacted


def test_registered_secret_detected(r: SecretRedactor) -> None:
    r.register_secret("my-exact-key-value")
    assert "stored_secret" in r.scan("payload with my-exact-key-value inside")
    assert "my-exact-key-value" not in r.redact("payload with my-exact-key-value inside")


def test_clean_text_untouched(r: SecretRedactor) -> None:
    text = "SOL technical score is 81 on the 4h timeframe."
    assert r.scan(text) == []
    assert r.redact(text) == text


def test_short_values_not_registered(r: SecretRedactor) -> None:
    r.register_secret("abc")
    assert r.scan("abc") == []
