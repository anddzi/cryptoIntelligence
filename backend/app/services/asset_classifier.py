"""Deterministic asset classification (Phase 9.5, block C).

Symbol lists + conservative name heuristics. When nothing matches, the
class is "crypto" for a normally-synced asset; "unknown" is reserved for
rows lacking symbol/name. Classes are recomputed on every market sync, so
list updates propagate without migrations.
"""

from __future__ import annotations

STABLECOIN_SYMBOLS = frozenset({
    "USDT", "USDC", "DAI", "TUSD", "USDE", "FDUSD", "PYUSD", "USDD", "GUSD",
    "USDP", "FRAX", "LUSD", "USDS", "BUSD", "EURC", "EURT", "USD1", "USDY",
    "USDX", "CRVUSD", "GHO", "MIM", "SUSD", "USDB", "AEUR", "XAUT", "PAXG",
})
# XAUT/PAXG are gold-backed, not USD — still "stable-value", excluded from setups.

LIQUID_STAKING_SYMBOLS = frozenset({
    "STETH", "WSTETH", "RETH", "CBETH", "METH", "WEETH", "EETH", "EZETH",
    "RSETH", "JITOSOL", "MSOL", "BNSOL", "SFRXETH", "FRXETH", "LSETH",
    "OSETH", "SWETH", "STSOL", "ANKRETH", "WBETH", "STMATIC", "SAVAX",
})

WRAPPED_SYMBOLS = frozenset({
    "WBTC", "WETH", "WBNB", "WMATIC", "WPOL", "WAVAX", "WTRX", "WFTM",
    "CBBTC", "TBTC", "BTCB", "RENBTC", "HBTC", "WSOL", "WKAVA",
})

EXCHANGE_TOKEN_SYMBOLS = frozenset({
    "BNB", "OKB", "CRO", "LEO", "KCS", "GT", "BGB", "MX", "HT", "FTT", "WOO",
})

MEMECOIN_SYMBOLS = frozenset({
    "DOGE", "SHIB", "PEPE", "WIF", "BONK", "FLOKI", "MEME", "BRETT",
    "POPCAT", "MOG", "PNUT", "FARTCOIN", "TURBO", "NEIRO", "SPX", "BOME",
    "MEW", "GIGA", "PONKE", "TRUMP", "MELANIA", "DOGS", "CAT", "AI16Z",
})

ASSET_CLASSES = (
    "crypto", "stablecoin", "wrapped", "liquid_staking",
    "exchange_token", "memecoin", "unknown",
)


def classify(symbol: str | None, name: str | None) -> str:
    if not symbol:
        return "unknown"
    sym = symbol.upper().strip()
    lname = (name or "").lower()

    if sym in STABLECOIN_SYMBOLS:
        return "stablecoin"
    if "stablecoin" in lname or (lname.endswith(" usd") and "wrapped" not in lname):
        return "stablecoin"
    if sym in LIQUID_STAKING_SYMBOLS or "staked" in lname or "liquid staking" in lname:
        return "liquid_staking"
    if sym in WRAPPED_SYMBOLS or lname.startswith("wrapped "):
        return "wrapped"
    if sym in EXCHANGE_TOKEN_SYMBOLS:
        return "exchange_token"
    if sym in MEMECOIN_SYMBOLS:
        return "memecoin"
    return "crypto"


def excluded_from_setups(asset_class: str) -> bool:
    """Stable-value assets can never be presented as setups (block C rule)."""
    return asset_class == "stablecoin"


def skipped_for_candles(asset_class: str) -> bool:
    """Stablecoins carry no chart signal — skip candle analysis by default."""
    return asset_class == "stablecoin"
