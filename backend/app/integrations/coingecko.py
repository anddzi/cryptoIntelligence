"""CoinGecko adapter (real HTTP via httpx).

Works keyless on the free tier (lower rate limits); a demo API key is
attached via the x-cg-demo-api-key header when configured. Pro-tier host
support is a later config option.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.integrations.base import (
    IntegrationProvider,
    IntegrationStatus,
    IntegrationTestResult,
)

logger = logging.getLogger(__name__)

PUBLIC_BASE_URL = "https://api.coingecko.com/api/v3"
_TIMEOUT = httpx.Timeout(15.0, connect=5.0)


class CoinGeckoAdapter(IntegrationProvider):
    provider_name = "coingecko"
    required_for_mvp = True
    secret_fields = ["api_key"]

    def __init__(
        self,
        api_key: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._client = client  # injectable for tests (MockTransport)

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._api_key:
            headers["x-cg-demo-api-key"] = self._api_key
        return headers

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        if self._client is not None:
            response = await self._client.get(path, params=params, headers=self._headers())
        else:
            async with httpx.AsyncClient(base_url=PUBLIC_BASE_URL, timeout=_TIMEOUT) as client:
                response = await client.get(path, params=params, headers=self._headers())
        response.raise_for_status()
        return response.json()

    async def test_connection(self) -> IntegrationTestResult:
        try:
            await self._get("/ping")
        except httpx.HTTPStatusError as exc:
            status = (
                IntegrationStatus.RATE_LIMITED
                if exc.response.status_code == 429
                else IntegrationStatus.ERROR
            )
            return IntegrationTestResult(
                ok=False, status=status,
                message=f"CoinGecko responded with HTTP {exc.response.status_code}.",
            )
        except Exception:
            logger.exception("CoinGecko connectivity test failed")
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.ERROR,
                message="CoinGecko is unreachable (network error or timeout).",
            )
        tier = "with API key" if self._api_key else "free tier (no key, lower rate limits)"
        return IntegrationTestResult(
            ok=True, status=IntegrationStatus.CONNECTED,
            message=f"CoinGecko connection successful — {tier}.",
        )

    async def fetch_markets(
        self, *, vs_currency: str = "usd", per_page: int = 250, page: int = 1
    ) -> list[dict[str, Any]]:
        """/coins/markets — assets + current ticker metrics in one call."""
        data = await self._get(
            "/coins/markets",
            params={
                "vs_currency": vs_currency,
                "order": "market_cap_desc",
                "per_page": per_page,
                "page": page,
                "sparkline": "false",
                "price_change_percentage": "1h,24h,7d",
            },
        )
        return list(data)
