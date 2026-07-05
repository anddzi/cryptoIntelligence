"""Provider registry — DEFINITIONS live here; STATE lives in the
``integrations`` table. ``GET /api/integrations`` merges both."""

from __future__ import annotations

from pydantic import BaseModel


class ProviderDefinition(BaseModel):
    name: str
    display_name: str
    why_needed: str
    required_for_mvp: bool
    secret_fields: list[str]
    tier: str = "unknown"  # free | paid | free_or_paid | unknown
    secret_optional: bool = False  # provider works without the key (reduced limits)
    deferred: bool = False  # designed now, implemented in a later phase
    enabled_by_default: bool = False
    docs_url: str | None = None


PROVIDER_DEFINITIONS: dict[str, ProviderDefinition] = {
    p.name: p
    for p in [
        ProviderDefinition(
            name="coingecko",
            display_name="CoinGecko",
            why_needed="Asset list, prices, market cap, volume, FDV, categories.",
            required_for_mvp=True,
            secret_fields=["api_key"],
            secret_optional=True,
            tier="free_or_paid",
            enabled_by_default=True,
        ),
        ProviderDefinition(
            name="ccxt",
            display_name="CCXT (public data)",
            why_needed=(
                "Exchange OHLCV candles and tickers. Public data only — "
                "no private keys, no trading."
            ),
            required_for_mvp=True,
            secret_fields=[],
            tier="free",
            enabled_by_default=True,
        ),
        ProviderDefinition(
            name="rss",
            display_name="RSS Feeds",
            why_needed="Crypto news, official project blogs, exchange announcements.",
            required_for_mvp=False,
            secret_fields=[],
            tier="free",
            enabled_by_default=True,
        ),
        ProviderDefinition(
            name="gdelt",
            display_name="GDELT",
            why_needed="Global news monitoring: macro, political, geopolitical coverage.",
            required_for_mvp=False,
            secret_fields=[],
            tier="free",
        ),
        ProviderDefinition(
            name="newsapi",
            display_name="News API",
            why_needed="Broader article discovery, source filtering, keyword searches.",
            required_for_mvp=False,
            secret_fields=["api_key"],
            tier="paid",
        ),
        ProviderDefinition(
            name="anthropic",
            display_name="Anthropic (Claude/Fable)",
            why_needed=(
                "Manual Deep Analysis and high-value explanations only. "
                "Never routine calculations."
            ),
            required_for_mvp=False,
            secret_fields=["api_key"],
            tier="paid",
            enabled_by_default=True,
        ),
        ProviderDefinition(
            name="x_twitter",
            display_name="X / Twitter",
            why_needed="Curated account monitoring and narrative velocity (post-MVP module).",
            required_for_mvp=False,
            secret_fields=["bearer_token", "api_key", "api_secret"],
            tier="paid",
            deferred=True,
        ),
        ProviderDefinition(
            name="fred",
            display_name="FRED",
            why_needed="Macro data: rates, inflation, unemployment (post-MVP module).",
            required_for_mvp=False,
            secret_fields=["api_key"],
            tier="free",
            deferred=True,
        ),
        ProviderDefinition(
            name="trading_economics",
            display_name="Economic Calendar",
            why_needed="CPI, PCE, NFP, GDP, Fed meetings and other macro events (post-MVP).",
            required_for_mvp=False,
            secret_fields=["api_key"],
            tier="paid",
            deferred=True,
        ),
        ProviderDefinition(
            name="telegram",
            display_name="Telegram Alerts",
            why_needed="Push alert delivery (deferred — MVP v1 alerts are in-app only).",
            required_for_mvp=False,
            secret_fields=["bot_token", "chat_id"],
            tier="free",
            deferred=True,
        ),
        ProviderDefinition(
            name="discord",
            display_name="Discord Alerts",
            why_needed="Webhook alert delivery (deferred — MVP v1 alerts are in-app only).",
            required_for_mvp=False,
            secret_fields=["webhook_url"],
            tier="free",
            deferred=True,
        ),
        ProviderDefinition(
            name="smtp",
            display_name="Email (SMTP)",
            why_needed="Email alert delivery (deferred — MVP v1 alerts are in-app only).",
            required_for_mvp=False,
            secret_fields=["host", "port", "user", "password", "from_address"],
            tier="free",
            deferred=True,
        ),
    ]
}


def get_definition(name: str) -> ProviderDefinition | None:
    return PROVIDER_DEFINITIONS.get(name)


def all_definitions() -> list[ProviderDefinition]:
    return list(PROVIDER_DEFINITIONS.values())
