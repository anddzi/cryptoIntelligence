"""X/Twitter adapter (Phase 10). Fully optional module.

Uses the official API v2 with a bearer token. Curated accounts only —
never firehose monitoring. Without a token the social module is disabled
and everything else keeps working (graceful degradation)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from app.integrations.base import (
    IntegrationProvider,
    IntegrationStatus,
    IntegrationTestResult,
)

logger = logging.getLogger(__name__)

API_BASE = "https://api.twitter.com"
_TIMEOUT = httpx.Timeout(20.0, connect=5.0)

# Curated defaults — editable via the x provider's non_secret_config.
# Authority follows 05_DATA_SOURCES §11: official > founder > journalist >
# analyst > influencer. Influencer posts are narrative attention, not fact.
DEFAULT_ACCOUNTS: list[dict[str, Any]] = [
    {"handle": "coinbase", "group": "exchange", "authority": 92},
    {"handle": "binance", "group": "exchange", "authority": 92},
    {"handle": "krakenfx", "group": "exchange", "authority": 90},
    {"handle": "ethereum", "group": "official", "authority": 95},
    {"handle": "solana", "group": "official", "authority": 95},
    {"handle": "SECGov", "group": "regulator", "authority": 96},
    {"handle": "federalreserve", "group": "regulator", "authority": 96},
    {"handle": "VitalikButerin", "group": "founder", "authority": 85},
    {"handle": "WuBlockchain", "group": "journalist", "authority": 70},
    {"handle": "tier10k", "group": "journalist", "authority": 68},
]

GROUP_AUTHORITY_DEFAULT = {
    "official": 95, "regulator": 96, "exchange": 90, "founder": 85,
    "journalist": 70, "analyst": 65, "influencer": 45,
}


@dataclass
class SocialPostDTO:
    external_id: str
    handle: str
    account_name: str | None
    group: str
    authority: int
    text: str
    url: str
    posted_at: datetime | None
    metrics: dict[str, int] = field(default_factory=dict)


class XAdapter(IntegrationProvider):
    provider_name = "x"
    required_for_mvp = False
    secret_fields = ["bearer_token"]

    def __init__(self, bearer_token: str, client: httpx.AsyncClient | None = None) -> None:
        self._token = bearer_token
        self._client = client  # injectable for tests

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._token}"}
        if self._client is not None:
            return await self._client.get(path, params=params, headers=headers)
        async with httpx.AsyncClient(base_url=API_BASE, timeout=_TIMEOUT) as client:
            return await client.get(path, params=params, headers=headers)

    async def test_connection(self) -> IntegrationTestResult:
        try:
            response = await self._get(
                "/2/users/by/username/coinbase", {"user.fields": "id"}
            )
        except Exception:
            logger.exception("X connectivity test failed")
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.ERROR,
                message="X API is unreachable (network error or timeout).",
            )
        if response.status_code == 401:
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.ERROR,
                message="X rejected the bearer token (401).",
            )
        if response.status_code == 429:
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.RATE_LIMITED,
                message="X is rate limiting requests.",
            )
        if response.status_code >= 400:
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.ERROR,
                message=f"X responded with HTTP {response.status_code}.",
            )
        return IntegrationTestResult(
            ok=True, status=IntegrationStatus.CONNECTED,
            message="X connection successful (curated-accounts mode).",
        )

    async def _user_id(self, handle: str) -> tuple[str, str] | None:
        response = await self._get(f"/2/users/by/username/{handle}")
        if response.status_code != 200:
            return None
        data = response.json().get("data") or {}
        return (data.get("id"), data.get("name")) if data.get("id") else None

    async def fetch_account_posts(
        self, account: dict[str, Any], max_results: int = 10
    ) -> list[SocialPostDTO]:
        handle = account["handle"]
        group = account.get("group", "influencer")
        authority = int(
            account.get("authority", GROUP_AUTHORITY_DEFAULT.get(group, 45))
        )
        resolved = await self._user_id(handle)
        if resolved is None:
            logger.debug("X handle not resolvable: %s", handle)
            return []
        user_id, name = resolved
        response = await self._get(
            f"/2/users/{user_id}/tweets",
            {
                "max_results": max(5, min(max_results, 100)),
                "tweet.fields": "created_at,public_metrics",
                "exclude": "replies,retweets",
            },
        )
        if response.status_code != 200:
            logger.debug("X timeline fetch failed for %s: %s", handle, response.status_code)
            return []
        posts: list[SocialPostDTO] = []
        for item in response.json().get("data", []):
            created = item.get("created_at")
            posted_at = (
                datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(UTC)
                if created
                else None
            )
            metrics = item.get("public_metrics", {})
            posts.append(
                SocialPostDTO(
                    external_id=str(item["id"]),
                    handle=handle,
                    account_name=name,
                    group=group,
                    authority=authority,
                    text=item.get("text", ""),
                    url=f"https://x.com/{handle}/status/{item['id']}",
                    posted_at=posted_at,
                    metrics={
                        "likes": int(metrics.get("like_count", 0)),
                        "retweets": int(metrics.get("retweet_count", 0)),
                        "replies": int(metrics.get("reply_count", 0)),
                    },
                )
            )
        return posts
