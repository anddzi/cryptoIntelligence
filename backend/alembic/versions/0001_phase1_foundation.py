"""Phase 1 foundation: extension check, integrations, integration_secrets,
job_runs, provider_usage + provider seed rows.

Revision ID: 0001
Revises:
Create Date: 2026-07-04

The TimescaleDB extension is created here so the extension is verified
working in Phase 1. The candles hypertable itself is created in the Phase 2
migration. If this migration fails on CREATE EXTENSION, the wrong Postgres
image is in use — see LOCAL_SETUP.md troubleshooting.
"""

from __future__ import annotations

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


# Provider seed data is inlined (not imported from the app registry) so the
# migration stays stable even if the registry evolves later.
# (name, enabled, status)
_SEED_PROVIDERS = [
    ("coingecko", True, "missing_key"),
    ("ccxt", True, "not_configured"),
    ("rss", True, "not_configured"),
    ("gdelt", False, "disabled"),
    ("newsapi", False, "disabled"),
    ("anthropic", True, "missing_key"),
    ("x_twitter", False, "disabled"),
    ("fred", False, "disabled"),
    ("trading_economics", False, "disabled"),
    ("telegram", False, "disabled"),
    ("discord", False, "disabled"),
    ("smtp", False, "disabled"),
]


def upgrade() -> None:
    # Verify TimescaleDB is available now, so Phase 2 (candles hypertable)
    # cannot be surprised by a wrong Postgres image.
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")

    op.create_table(
        "integrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False, unique=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "status", sa.String(32), nullable=False, server_default="not_configured"
        ),
        sa.Column("has_secret", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("masked_secret", sa.String(64), nullable=True),
        sa.Column("last_successful_sync", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "rate_limit_status",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "non_secret_config",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "integration_secrets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False, unique=True),
        sa.Column("encrypted_secret", postgresql.JSONB(), nullable=False),
        sa.Column("key_version", sa.String(16), nullable=False, server_default="v1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "job_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_name", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("provider", sa.String(64), nullable=True),
        sa.Column("records_processed", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.create_index("ix_job_runs_name_started", "job_runs", ["job_name", "started_at"])

    op.create_table(
        "provider_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "rate_limited_count", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("tokens_input", sa.Integer(), nullable=True),
        sa.Column("tokens_output", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 6), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.UniqueConstraint("provider", "window_start", name="uq_provider_usage_window"),
    )

    integrations = sa.table(
        "integrations",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("provider", sa.String),
        sa.column("enabled", sa.Boolean),
        sa.column("status", sa.String),
    )
    op.bulk_insert(
        integrations,
        [
            {
                "id": uuid.uuid4(),
                "provider": name,
                "enabled": enabled,
                "status": status,
            }
            for name, enabled, status in _SEED_PROVIDERS
        ],
    )


def downgrade() -> None:
    op.drop_table("provider_usage")
    op.drop_index("ix_job_runs_name_started", table_name="job_runs")
    op.drop_table("job_runs")
    op.drop_table("integration_secrets")
    op.drop_table("integrations")
    # The timescaledb extension is intentionally NOT dropped.
