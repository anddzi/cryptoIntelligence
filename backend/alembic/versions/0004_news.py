"""Phase 6: news_articles, news_events, news_event_articles, news_event_assets.

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-05
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_JSONB_EMPTY_OBJ = sa.text("'{}'::jsonb")


def upgrade() -> None:
    op.create_table(
        "news_articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("source_name", sa.String(128)),
        sa.Column("source_url", sa.Text()),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False, unique=True),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("language", sa.String(8)),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("raw_summary", sa.Text()),
        sa.Column("credibility_score", sa.Integer()),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=_JSONB_EMPTY_OBJ),
    )
    op.create_index("ix_news_articles_published", "news_articles", ["published_at"])
    op.create_index("ix_news_articles_hash", "news_articles", ["content_hash"])

    op.create_table(
        "news_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("event_type", sa.String(32)),
        sa.Column("summary", sa.Text()),
        sa.Column("sentiment", sa.String(16)),
        sa.Column("impact_score", sa.Integer()),
        sa.Column("confidence_score", sa.Integer()),
        sa.Column("is_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_rumor", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("primary_source", sa.String(128)),
        sa.Column("sources_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True)),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=_JSONB_EMPTY_OBJ),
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
    op.create_index("ix_news_events_last_seen", "news_events", ["last_seen_at"])

    op.create_table(
        "news_event_articles",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("news_events.id"),
            primary_key=True,
        ),
        sa.Column(
            "article_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("news_articles.id"),
            primary_key=True,
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    op.create_table(
        "news_event_assets",
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("news_events.id"),
            primary_key=True,
        ),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("relevance_score", sa.Integer()),
        sa.Column("direction", sa.String(16)),
        sa.Column("reason", sa.Text()),
    )


def downgrade() -> None:
    op.drop_table("news_event_assets")
    op.drop_table("news_event_articles")
    op.drop_index("ix_news_events_last_seen", table_name="news_events")
    op.drop_table("news_events")
    op.drop_index("ix_news_articles_hash", table_name="news_articles")
    op.drop_index("ix_news_articles_published", table_name="news_articles")
    op.drop_table("news_articles")
