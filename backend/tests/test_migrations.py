"""Runs only against a real TimescaleDB instance.

    export TEST_DATABASE_URL=postgresql://crypto_user:crypto_password@localhost:5432/crypto_terminal_test
    uv run pytest tests/test_migrations.py
"""

from __future__ import annotations

import os

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL not set (requires a TimescaleDB instance)",
)


def test_upgrade_and_downgrade() -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    from alembic import command

    os.environ["DATABASE_URL"] = TEST_DATABASE_URL or ""
    from app.core.config import get_settings

    get_settings.cache_clear()

    config = Config("alembic.ini")
    command.upgrade(config, "head")

    engine = create_engine(TEST_DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1))
    with engine.connect() as conn:
        ext = conn.execute(
            text("SELECT count(*) FROM pg_extension WHERE extname = 'timescaledb'")
        ).scalar()
        assert ext == 1

        providers = conn.execute(text("SELECT count(*) FROM integrations")).scalar()
        assert providers is not None and providers >= 12

    command.downgrade(config, "base")
    with engine.connect() as conn:
        remaining = conn.execute(
            text(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_name IN ('integrations', 'integration_secrets', "
                "'job_runs', 'provider_usage')"
            )
        ).scalar()
        assert remaining == 0
    engine.dispose()
