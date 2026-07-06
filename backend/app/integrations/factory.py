"""Builds the right provider implementation for a definition.

coingecko/ccxt get real adapters from Phase 2; everything else keeps the
honest Phase 1 stub until its own phase. Tests monkeypatch build_provider.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.integrations.anthropic_adapter import AnthropicAdapter
from app.integrations.base import IntegrationProvider
from app.integrations.ccxt_public import CCXTPublicAdapter
from app.integrations.coingecko import CoinGeckoAdapter
from app.integrations.registry import ProviderDefinition
from app.integrations.stubs import StubProvider


def build_provider(
    definition: ProviderDefinition,
    *,
    has_secret: bool,
    enabled: bool,
    secret_values: dict[str, str] | None = None,
) -> IntegrationProvider:
    if definition.name == "coingecko":
        api_key = (secret_values or {}).get("api_key")
        return CoinGeckoAdapter(api_key=api_key)
    if definition.name == "ccxt":
        return CCXTPublicAdapter()
    if definition.name == "x" and has_secret:
        token = (secret_values or {}).get("bearer_token") or (secret_values or {}).get("key", "")
        from app.integrations.x_adapter import XAdapter

        return XAdapter(bearer_token=token)
    if definition.name == "anthropic" and has_secret:
        api_key = (secret_values or {}).get("api_key", "")
        return AnthropicAdapter(api_key=api_key, model=get_settings().ai.ai_model)
    if definition.name == "anthropic":
        api_key = (secret_values or {}).get("api_key")
        if api_key:
            return AnthropicAdapter(api_key=api_key, model=get_settings().ai.ai_model)
    return StubProvider(definition, has_secret=has_secret, enabled=enabled)
