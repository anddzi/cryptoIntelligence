"""CCXT public-data adapter — OHLCV candles and canonical pair resolution.

Public endpoints only. No private keys, no trading, ever (product boundary).

Canonical candle source rule (approved decision #8):
  1. Binance <SYMBOL>/USDT
  2. Coinbase <SYMBOL>/USD
  3. Kraken <SYMBOL>/USD, then <SYMBOL>/USDT
"""

from __future__ import annotations

import logging
from typing import Any

from app.integrations.base import (
    IntegrationProvider,
    IntegrationStatus,
    IntegrationTestResult,
)

logger = logging.getLogger(__name__)

CANONICAL_PRIORITY: list[tuple[str, str]] = [
    ("binance", "{symbol}/USDT"),
    ("coinbase", "{symbol}/USD"),
    ("kraken", "{symbol}/USD"),
    ("kraken", "{symbol}/USDT"),
]


def _build_exchange(exchange_id: str) -> Any:
    import ccxt.async_support as ccxt_async

    exchange_class = getattr(ccxt_async, exchange_id)
    return exchange_class({"enableRateLimit": True})


class CCXTPublicAdapter(IntegrationProvider):
    provider_name = "ccxt"
    required_for_mvp = True
    secret_fields: list[str] = []

    def __init__(self, exchange_factory: Any = None) -> None:
        # exchange_factory(exchange_id) -> ccxt exchange; injectable for tests.
        self._exchange_factory = exchange_factory or _build_exchange
        self._markets_cache: dict[str, dict[str, Any]] = {}

    async def _load_markets(self, exchange_id: str) -> dict[str, Any]:
        if exchange_id not in self._markets_cache:
            exchange = self._exchange_factory(exchange_id)
            try:
                self._markets_cache[exchange_id] = await exchange.load_markets()
            finally:
                await exchange.close()
        return self._markets_cache[exchange_id]

    async def preload_markets(self, exchange_ids: list[str] | None = None) -> dict[str, int]:
        """Load and cache markets for all priority exchanges ONCE per sync run.
        A failing exchange is tolerated (empty markets -> its pairs skip fast)."""
        ids = exchange_ids or sorted({eid for eid, _ in CANONICAL_PRIORITY})
        loaded: dict[str, int] = {}
        for exchange_id in ids:
            try:
                markets = await self._load_markets(exchange_id)
                loaded[exchange_id] = len(markets)
            except Exception:
                logger.warning(
                    "Market preload failed for %s; its pairs will be skipped",
                    exchange_id,
                )
                self._markets_cache[exchange_id] = {}
                loaded[exchange_id] = 0
        return loaded

    def pair_available(self, exchange_id: str, pair: str) -> bool:
        """Fast cache-only check — call after preload_markets()."""
        market = self._markets_cache.get(exchange_id, {}).get(pair)
        return bool(market and market.get("active", True))

    async def test_connection(self) -> IntegrationTestResult:
        try:
            markets = await self._load_markets("binance")
        except Exception:
            logger.exception("CCXT connectivity test failed")
            return IntegrationTestResult(
                ok=False, status=IntegrationStatus.ERROR,
                message="Could not load Binance public markets via CCXT.",
            )
        return IntegrationTestResult(
            ok=True, status=IntegrationStatus.CONNECTED,
            message=f"CCXT public data OK — Binance lists {len(markets)} markets.",
        )

    async def resolve_canonical_pair(self, symbol: str) -> tuple[str, str] | None:
        """Deterministic canonical source rule. Returns (exchange, pair) or
        None when the asset trades on none of the priority venues."""
        symbol = symbol.upper()
        for exchange_id, template in CANONICAL_PRIORITY:
            pair = template.format(symbol=symbol)
            if exchange_id in self._markets_cache:
                markets = self._markets_cache[exchange_id]
            else:
                try:
                    markets = await self._load_markets(exchange_id)
                except Exception:
                    logger.warning("Skipping %s during canonical resolution", exchange_id)
                    self._markets_cache[exchange_id] = {}
                    continue
            market = markets.get(pair)
            if market and market.get("active", True):
                return exchange_id, pair
        return None

    async def fetch_ohlcv(
        self, exchange_id: str, pair: str, timeframe: str, limit: int = 500
    ) -> list[list[float]]:
        """Raw CCXT OHLCV rows: [ms_timestamp, open, high, low, close, volume]."""
        exchange = self._exchange_factory(exchange_id)
        try:
            rows = await exchange.fetch_ohlcv(pair, timeframe=timeframe, limit=limit)
        finally:
            await exchange.close()
        return list(rows)
