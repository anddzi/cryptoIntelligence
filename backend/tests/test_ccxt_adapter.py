from __future__ import annotations

from typing import Any

from app.integrations.ccxt_public import CCXTPublicAdapter


class FakeExchange:
    def __init__(self, markets: dict[str, Any], ohlcv: list[list[float]] | None = None):
        self._markets = markets
        self._ohlcv = ohlcv or []
        self.closed = False
        self.last_fetch: tuple[str, str, int] | None = None

    async def load_markets(self) -> dict[str, Any]:
        return self._markets

    async def fetch_ohlcv(self, pair: str, timeframe: str, limit: int) -> list[list[float]]:
        self.last_fetch = (pair, timeframe, limit)
        return self._ohlcv

    async def close(self) -> None:
        self.closed = True


def make_factory(per_exchange: dict[str, FakeExchange]):
    def factory(exchange_id: str) -> FakeExchange:
        return per_exchange[exchange_id]
    return factory


async def test_canonical_prefers_binance_usdt() -> None:
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({"SOL/USDT": {"active": True}}),
            "coinbase": FakeExchange({"SOL/USD": {"active": True}}),
            "kraken": FakeExchange({}),
        })
    )
    assert await adapter.resolve_canonical_pair("sol") == ("binance", "SOL/USDT")


async def test_canonical_falls_back_to_coinbase_then_kraken() -> None:
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({}),
            "coinbase": FakeExchange({"SOL/USD": {"active": True}}),
            "kraken": FakeExchange({"SOL/USD": {"active": True}}),
        })
    )
    assert await adapter.resolve_canonical_pair("SOL") == ("coinbase", "SOL/USD")

    adapter2 = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({}),
            "coinbase": FakeExchange({}),
            "kraken": FakeExchange({"SOL/USDT": {"active": True}}),
        })
    )
    assert await adapter2.resolve_canonical_pair("SOL") == ("kraken", "SOL/USDT")


async def test_canonical_none_when_unlisted() -> None:
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({}),
            "coinbase": FakeExchange({}),
            "kraken": FakeExchange({}),
        })
    )
    assert await adapter.resolve_canonical_pair("OBSCURE") is None


async def test_inactive_market_skipped() -> None:
    adapter = CCXTPublicAdapter(
        exchange_factory=make_factory({
            "binance": FakeExchange({"SOL/USDT": {"active": False}}),
            "coinbase": FakeExchange({"SOL/USD": {"active": True}}),
            "kraken": FakeExchange({}),
        })
    )
    assert await adapter.resolve_canonical_pair("SOL") == ("coinbase", "SOL/USD")


async def test_fetch_ohlcv_closes_exchange() -> None:
    fake = FakeExchange({}, ohlcv=[[1720000000000, 1, 2, 0.5, 1.5, 1000]])
    adapter = CCXTPublicAdapter(exchange_factory=lambda _: fake)
    rows = await adapter.fetch_ohlcv("binance", "SOL/USDT", "1h", limit=500)
    assert rows[0][4] == 1.5
    assert fake.last_fetch == ("SOL/USDT", "1h", 500)
    assert fake.closed is True
