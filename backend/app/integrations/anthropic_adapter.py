"""Anthropic adapter (Phase 8). The ONLY place that talks to the AI API.

Receives already-compressed, already-redaction-checked prompts from
ai_service — never raw data, never secrets, never the database.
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

API_BASE = "https://api.anthropic.com"
API_VERSION = "2023-06-01"
_TIMEOUT = httpx.Timeout(120.0, connect=10.0)


class AnthropicAdapter(IntegrationProvider):
    provider_name = "anthropic"
    required_for_mvp = False
    secret_fields = ["api_key"]

    def __init__(
        self,
        api_key: str,
        model: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._client = client  # injectable for tests

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self._api_key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
        }

    async def _request(
        self, method: str, path: str, json: dict[str, Any] | None = None
    ) -> httpx.Response:
        if self._client is not None:
            return await self._client.request(
                method, path, json=json, headers=self._headers()
            )
        async with httpx.AsyncClient(base_url=API_BASE, timeout=_TIMEOUT) as client:
            return await client.request(method, path, json=json, headers=self._headers())

    async def test_connection(self) -> IntegrationTestResult:
        try:
            response = await self._request("GET", "/v1/models")
        except Exception:
            logger.exception("Anthropic connectivity test failed")
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.ERROR,
                message="Anthropic API is unreachable (network error or timeout).",
            )
        if response.status_code == 401:
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.ERROR,
                message="Anthropic rejected the API key (401).",
            )
        if response.status_code == 429:
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.RATE_LIMITED,
                message="Anthropic is rate limiting requests.",
            )
        if response.status_code >= 400:
            return IntegrationTestResult(
                ok=False,
                status=IntegrationStatus.ERROR,
                message=f"Anthropic responded with HTTP {response.status_code}.",
            )
        return IntegrationTestResult(
            ok=True,
            status=IntegrationStatus.CONNECTED,
            message=f"Anthropic connection successful (model: {self._model}).",
        )

    async def analyze(
        self, system: str, prompt: str, max_tokens: int
    ) -> tuple[str, dict[str, int]]:
        """Returns (text, {"input_tokens": ..., "output_tokens": ...})."""
        response = await self._request(
            "POST",
            "/v1/messages",
            json={
                "model": self._model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        response.raise_for_status()
        data = response.json()
        text = "".join(
            block.get("text", "")
            for block in data.get("content", [])
            if block.get("type") == "text"
        )
        usage = data.get("usage", {})
        return text, {
            "input_tokens": int(usage.get("input_tokens", 0)),
            "output_tokens": int(usage.get("output_tokens", 0)),
        }
