from __future__ import annotations

import numpy as np
import pandas as pd

from app.services.indicator_service import (
    compute_indicator_frame,
    rsi,
    support_resistance,
)


def make_df(closes: list[float], volumes: list[float] | None = None) -> pd.DataFrame:
    n = len(closes)
    volumes = volumes or [1000.0] * n
    return pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC"),
            "open": closes,
            "high": [c * 1.01 for c in closes],
            "low": [c * 0.99 for c in closes],
            "close": closes,
            "volume": volumes,
        }
    )


def test_rsi_edge_cases() -> None:
    flat = pd.Series([100.0] * 40)
    assert rsi(flat).iloc[-1] == 50.0  # no gains, no losses

    rising = pd.Series([100.0 + i for i in range(40)])
    assert rsi(rising).iloc[-1] == 100.0  # no losses

    falling = pd.Series([100.0 - i for i in range(40)])
    assert rsi(falling).iloc[-1] < 5.0


def test_rsi_is_deterministic_and_bounded() -> None:
    rng = np.random.default_rng(seed=42)
    closes = list(100 + np.cumsum(rng.normal(0, 1, 120)))
    df = make_df(closes)
    first = compute_indicator_frame(df)["rsi_14"].iloc[-1]
    second = compute_indicator_frame(df)["rsi_14"].iloc[-1]
    assert first == second
    assert 0 <= first <= 100


def test_ema_ordering_in_uptrend() -> None:
    df = make_df([100.0 * (1.01**i) for i in range(220)])
    frame = compute_indicator_frame(df)
    last = frame.iloc[-1]
    assert last["close"] > last["ema_20"] > last["ema_50"] > last["ema_200"]
    assert last["macd_histogram"] > 0


def test_ema200_nan_with_short_history() -> None:
    df = make_df([100.0 + i for i in range(60)])
    frame = compute_indicator_frame(df)
    assert pd.isna(frame["ema_200"].iloc[-1])
    assert not pd.isna(frame["ema_50"].iloc[-1])


def test_bollinger_and_atr_sanity() -> None:
    df = make_df([100.0] * 50)
    frame = compute_indicator_frame(df)
    last = frame.iloc[-1]
    # Flat series: bands collapse onto the mid, ATR reflects the 2% H-L range
    assert abs(last["bollinger_upper"] - last["bollinger_middle"]) < 1e-9
    assert abs(last["atr_14"] - 2.0) < 0.1


def test_volume_spike_ratio() -> None:
    volumes = [1000.0] * 59 + [3000.0]
    df = make_df([100.0 + i * 0.1 for i in range(60)], volumes)
    frame = compute_indicator_frame(df)
    assert frame["volume_spike_ratio"].iloc[-1] > 2.5


def test_support_resistance_levels() -> None:
    closes = [100.0 + 10 * np.sin(i / 5) for i in range(80)]
    df = make_df(closes)
    supports, resistances = support_resistance(df)
    assert supports and resistances
    assert min(supports) < min(closes[-20:])  # includes the 60-window low
    assert max(resistances) >= max(closes[-20:]) * 0.99
