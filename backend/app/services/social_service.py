"""Social intelligence pipeline (Phase 10): normalize curated posts,
classify, score virality, cluster narratives, attach assets.

X is not a source of truth: influencer content is narrative attention.
Only official/regulator/exchange groups can mark something confirmed."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.x_adapter import SocialPostDTO
from app.models.asset import Asset
from app.models.global_intel import SocialPost
from app.services import news_analysis

OFFICIAL_GROUPS = {"official", "regulator", "exchange"}

_CLASS_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("regulatory_statement", re.compile(r"\b(sec|cftc|regulat|enforcement|charges)\b", re.I)),
    ("governance_update", re.compile(r"\b(governance|proposal|vote|snapshot)\b", re.I)),
    ("technical_update", re.compile(r"\b(mainnet|testnet|upgrade|release|deploy)\b", re.I)),
    ("official_announcement", re.compile(r"\b(announc|launch|listing|partner)\b", re.I)),
    ("marketing", re.compile(r"\b(giveaway|airdrop|join us|don't miss)\b", re.I)),
]


def classify_post(text: str, group: str) -> tuple[str, bool]:
    """Returns (post_class, is_rumor)."""
    rumor = news_analysis.is_rumor(text)
    for label, pattern in _CLASS_RULES:
        if pattern.search(text):
            if label == "official_announcement" and group not in OFFICIAL_GROUPS:
                return ("narrative_mention", rumor)
            return (label, rumor)
    if rumor:
        return ("rumor", True)
    if group in {"analyst", "influencer", "journalist"}:
        return ("opinion", False)
    return ("narrative_mention", False)


def virality_score(metrics: dict[str, int]) -> int:
    engagement = metrics.get("likes", 0) + 2 * metrics.get("retweets", 0)
    if engagement >= 10_000:
        return 95
    if engagement >= 2_000:
        return 80
    if engagement >= 500:
        return 60
    if engagement >= 100:
        return 40
    return 20


async def ingest_posts(
    session: AsyncSession, posts: list[SocialPostDTO]
) -> dict[str, int]:
    stored = 0
    duplicates = 0
    for dto in posts:
        exists = (
            await session.execute(
                select(SocialPost.id).where(
                    SocialPost.provider == "x",
                    SocialPost.external_id == dto.external_id,
                )
            )
        ).scalar_one_or_none()
        if exists is not None:
            duplicates += 1
            continue
        post_class, rumor = classify_post(dto.text, dto.group)
        session.add(
            SocialPost(
                provider="x",
                external_id=dto.external_id,
                account_handle=dto.handle,
                account_name=dto.account_name,
                account_group=dto.group,
                account_authority_score=dto.authority,
                text=dto.text[:2000],
                url=dto.url,
                posted_at=dto.posted_at,
                post_class=post_class,
                is_rumor=rumor,
                virality_score=virality_score(dto.metrics),
                metrics=dto.metrics,
            )
        )
        stored += 1
    await session.commit()
    return {"records_processed": stored, "posts_stored": stored, "duplicates": duplicates}


async def narratives(
    session: AsyncSession, *, window_hours: int = 48, limit: int = 12
) -> list[dict[str, Any]]:
    """Cluster recent posts into narratives by title-token similarity.
    Confirmed only when an official-group account is in the cluster."""
    since = datetime.now(UTC) - timedelta(hours=window_hours)
    posts = (
        (
            await session.execute(
                select(SocialPost)
                .where(SocialPost.posted_at >= since)
                .order_by(SocialPost.posted_at.desc())
                .limit(500)
            )
        )
        .scalars()
        .all()
    )
    assets = [
        {"id": row[0], "symbol": row[1], "name": row[2]}
        for row in (
            await session.execute(
                select(Asset.id, Asset.symbol, Asset.name).where(Asset.is_active.is_(True))
            )
        ).all()
    ]
    symbol_by_id = {a["id"]: a["symbol"] for a in assets}

    clusters: list[dict[str, Any]] = []
    for post in posts:
        tokens = news_analysis.title_tokens(post.text[:200])
        best = None
        best_sim = 0.0
        for cluster in clusters:
            sim = news_analysis.jaccard(tokens, cluster["tokens"])
            if sim >= 0.4 and sim > best_sim:
                best, best_sim = cluster, sim
        if best is None:
            best = {
                "tokens": tokens,
                "posts": [],
                "topic": post.text[:90],
                "max_authority": 0,
                "max_virality": 0,
                "official": False,
                "rumor_only": True,
                "asset_ids": set(),
            }
            clusters.append(best)
        best["posts"].append(post)
        best["tokens"] |= tokens
        best["max_authority"] = max(best["max_authority"], post.account_authority_score or 0)
        best["max_virality"] = max(best["max_virality"], post.virality_score or 0)
        if (post.account_group or "") in OFFICIAL_GROUPS:
            best["official"] = True
        if not post.is_rumor:
            best["rumor_only"] = False
        for match in news_analysis.match_assets(post.text, assets):
            best["asset_ids"].add(match["asset_id"])

    out = []
    for cluster in clusters:
        count = len(cluster["posts"])
        attention = min(
            100,
            round(
                0.4 * cluster["max_virality"]
                + 0.3 * cluster["max_authority"]
                + min(count * 6, 30)
            ),
        )
        out.append(
            {
                "topic": cluster["topic"],
                "posts_count": count,
                "social_attention_score": attention,
                "authority_score": cluster["max_authority"],
                "is_confirmed": cluster["official"] and not cluster["rumor_only"],
                "is_rumor_only": cluster["rumor_only"],
                "affected_assets": sorted(
                    symbol_by_id[a] for a in cluster["asset_ids"] if a in symbol_by_id
                ),
                "top_source": max(
                    cluster["posts"], key=lambda p: p.account_authority_score or 0
                ).account_handle,
            }
        )
    out.sort(key=lambda n: n["social_attention_score"], reverse=True)
    return out[:limit]


async def list_posts(
    session: AsyncSession, *, account: str | None = None, limit: int = 50
) -> list[dict[str, Any]]:
    query = select(SocialPost).order_by(SocialPost.posted_at.desc().nulls_last())
    if account:
        query = query.where(SocialPost.account_handle == account)
    rows = (await session.execute(query.limit(min(limit, 200)))).scalars().all()
    return [
        {
            "handle": r.account_handle,
            "group": r.account_group,
            "authority": r.account_authority_score,
            "text": r.text,
            "url": r.url,
            "posted_at": r.posted_at,
            "post_class": r.post_class,
            "is_rumor": r.is_rumor,
            "virality_score": r.virality_score,
        }
        for r in rows
    ]
