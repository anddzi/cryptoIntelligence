"""Phase 8: ai_analyses.

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-05
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True)),
        sa.Column("analysis_type", sa.String(64), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("prompt_version", sa.String(32)),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("input_summary", postgresql.JSONB(), nullable=False),
        sa.Column("output_json", postgresql.JSONB()),
        sa.Column("raw_output", sa.Text()),
        sa.Column("status", sa.String(16), nullable=False, server_default="success"),
        sa.Column("error_message", sa.Text()),
        sa.Column(
            "token_usage",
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
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("analysis_type", "model", "input_hash"),
    )
    op.create_index("ix_ai_analyses_asset", "ai_analyses", ["asset_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_analyses_asset", table_name="ai_analyses")
    op.drop_table("ai_analyses")
