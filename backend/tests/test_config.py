from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import DatabaseSettings, Settings
from tests.conftest import TEST_AUTH_TOKEN


def test_settings_load_from_env() -> None:
    settings = Settings()
    assert settings.app.is_development
    assert settings.auth.auth_enabled
    assert settings.liquidity.min_volume_24h_usd == 1_000_000
    assert settings.ai.ai_model == "claude-fable-5"
    assert settings.universe.tier1_timeframes == ["15m", "1h", "4h", "1d"]


def test_secret_values_masked_in_repr() -> None:
    settings = Settings()
    rendered = repr(settings) + str(settings)
    assert TEST_AUTH_TOKEN not in rendered


def test_missing_auth_token_fails_with_clear_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AUTH_TOKEN", raising=False)
    with pytest.raises(ValidationError) as excinfo:
        Settings()
    assert "AUTH_TOKEN" in str(excinfo.value)
    # The error names the variable, never a value.
    assert TEST_AUTH_TOKEN not in str(excinfo.value)


def test_short_auth_token_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_TOKEN", "too-short")
    with pytest.raises(ValidationError):
        Settings()


def test_auth_disable_ignored_outside_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    settings = Settings()
    assert settings.auth.auth_enabled is True
    assert any("AUTH_ENABLED" in w for w in settings.startup_warnings)


def test_auth_disable_honored_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    settings = Settings()
    assert settings.auth.auth_enabled is False
    assert settings.startup_warnings == []


def test_invalid_fernet_key_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_ENCRYPTION_KEY", "not-a-fernet-key")
    with pytest.raises(ValidationError) as excinfo:
        Settings()
    assert "SECRET_ENCRYPTION_KEY" in str(excinfo.value)


def test_database_url_driver_conversion() -> None:
    db = DatabaseSettings(database_url="postgresql://u:p@h:5432/d")
    assert db.async_url.startswith("postgresql+asyncpg://")
    assert db.sync_url.startswith("postgresql+psycopg://")

    explicit = DatabaseSettings(database_url="postgresql+psycopg2://u:p@h/d")
    assert explicit.async_url.startswith("postgresql+asyncpg://")

    sqlite = DatabaseSettings(database_url="sqlite+aiosqlite://")
    assert sqlite.async_url == "sqlite+aiosqlite://"
