from __future__ import annotations

import numpy as np

from app.services.technical_scoring import assess
from tests.test_indicators import make_df


def bullish_df():
    # Steady uptrend with above-average, rising volume
    closes = [100.0 * (1.004**i) for i in range(220)]
    volumes = [1000.0 + 5 * i for i in range(220)]
    return make_df(closes, volumes)


def test_bullish_setup_scores_high_with_explanations() -> None:
    result = assess(bullish_df())
    assert result.score >= 65
    assert result.trend_state == "bullish"
    assert result.momentum_state in {"strong", "overbought"}
    assert any("EMA 20" in line for line in result.explanation)
    assert any("EMA 200" not in line or "unavailable" not in line
               for line in result.explanation)
    assert result.support_levels and result.resistance_levels
    assert result.indicators["rsi_14"] is not None


def test_deterministic_same_input_same_score() -> None:
    df = bullish_df()
    assert assess(df).score == assess(df).score


def test_overextended_pump_is_penalized() -> None:
    # Flat base, then a violent +40% squeeze on the final candles
    closes = [100.0] * 180 + [100.0 * (1.05**i) for i in range(1, 9)]
    volumes = [1000.0] * 188
    result = assess(make_df(closes, volumes))
    assert "price_extended" in result.risk_flags
    assert any("extended" in p for p in result.penalties)
    baseline = assess(bullish_df())
    assert result.score < baseline.score  # penalty bites


def test_bearish_downtrend_detected() -> None:
    closes = [100.0 * (0.996**i) for i in range(220)]
    result = assess(make_df(closes))
    assert result.trend_state == "bearish"
    assert result.score < 45


def test_weak_volume_flagged_in_uptrend() -> None:
    closes = [100.0 * (1.003**i) for i in range(120)]
    volumes = [2000.0] * 115 + [500.0] * 5  # drying up on recent candles
    result = assess(make_df(closes, volumes))
    assert "weak_volume" in result.risk_flags
    assert any("lacks volume confirmation" in p for p in result.penalties)


def test_insufficient_data_short_history() -> None:
    result = assess(make_df([100.0 + i for i in range(10)]))
    assert result.insufficient_data is True
    assert result.score == 0
    assert "insufficient_data" in result.risk_flags
    assert result.explanation  # explains WHY


def test_flat_market_is_sideways_not_bullish() -> None:
    rng = np.random.default_rng(seed=7)
    closes = list(100 + rng.normal(0, 0.2, 150))
    result = assess(make_df(closes))
    assert result.trend_state in {"sideways", "bearish"}
