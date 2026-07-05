"""Technical scoring (Phase 4) — deterministic rules, fully explained.

Score = trend (0-35) + momentum (0-25) + volume (0-20) + structure (0-20),
minus penalties, clamped to 0-100. Every point awarded or deducted produces
an explanation string (rule: a high score must always include explanation).

No AI is involved anywhere in this module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.services.indicator_service import (
    MIN_CANDLES,
    compute_indicator_frame,
    support_resistance,
)


@dataclass
class TechnicalAssessment:
    score: int
    trend_state: str
    momentum_state: str
    volatility_state: str
    volume_state: str
    risk_flags: list[str] = field(default_factory=list)
    support_levels: list[float] = field(default_factory=list)
    resistance_levels: list[float] = field(default_factory=list)
    explanation: list[str] = field(default_factory=list)
    penalties: list[str] = field(default_factory=list)
    indicators: dict[str, float | None] = field(default_factory=dict)
    timestamp: Any = None
    insufficient_data: bool = False


def _val(row: pd.Series, column: str) -> float | None:
    value = row.get(column)
    if value is None or pd.isna(value):
        return None
    return float(value)


def assess(df: pd.DataFrame) -> TechnicalAssessment:
    """df: OHLCV ascending. Uses the last CLOSED candle row."""
    if len(df) < MIN_CANDLES:
        return TechnicalAssessment(
            score=0,
            trend_state="unknown",
            momentum_state="unknown",
            volatility_state="unknown",
            volume_state="unknown",
            risk_flags=["insufficient_data"],
            explanation=[
                f"Only {len(df)} candles available; at least {MIN_CANDLES} are "
                "required for a reliable technical assessment."
            ],
            insufficient_data=True,
            timestamp=df["timestamp"].iloc[-1] if len(df) else None,
        )

    frame = compute_indicator_frame(df)
    row = frame.iloc[-1]
    close = float(row["close"])

    ema_20 = _val(row, "ema_20")
    ema_50 = _val(row, "ema_50")
    ema_200 = _val(row, "ema_200")
    rsi_value = _val(row, "rsi_14")
    macd_hist = _val(row, "macd_histogram")
    atr_value = _val(row, "atr_14")
    bb_middle = _val(row, "bollinger_middle")
    bb_std = _val(row, "bollinger_std")
    spike = _val(row, "volume_spike_ratio")

    explanation: list[str] = []
    penalties: list[str] = []
    risk_flags: list[str] = []
    score = 0

    # ---- Trend (max 35) -------------------------------------------------
    if ema_20 is not None and close > ema_20:
        score += 10
        explanation.append("Price is above EMA 20.")
    if ema_50 is not None and close > ema_50:
        score += 10
        explanation.append("Price is above EMA 50.")
    ema_separation = (
        (ema_20 - ema_50) / ema_50
        if ema_20 is not None and ema_50 is not None and ema_50 > 0
        else None
    )
    if ema_separation is not None and ema_separation > 0.0005:
        score += 8
        explanation.append("EMA 20 is above EMA 50 (short-term trend alignment).")
    if ema_200 is not None:
        if ema_50 is not None and ema_50 > ema_200:
            score += 7
            explanation.append("EMA 50 is above EMA 200 (long-term trend alignment).")
    else:
        explanation.append(
            "EMA 200 unavailable (insufficient history); long-term alignment "
            "points are not awarded."
        )

    # ---- Momentum (max 25) ----------------------------------------------
    if macd_hist is not None and macd_hist > 0:
        score += 10
        explanation.append("MACD histogram is positive.")
    if rsi_value is not None:
        if 50 <= rsi_value <= 70:
            score += 15
            explanation.append(f"RSI is constructive at {rsi_value:.0f}.")
        elif 45 <= rsi_value < 50:
            score += 8
            explanation.append(f"RSI is neutral at {rsi_value:.0f}.")
        elif rsi_value > 70:
            score += 5
            explanation.append(
                f"RSI is elevated at {rsi_value:.0f}; momentum strong but hot."
            )

    # ---- Volume (max 20) -------------------------------------------------
    if spike is not None:
        if spike >= 2.0:
            score += 20
            explanation.append(f"Volume is {spike:.1f}x the 20-period average (spike).")
        elif spike >= 1.2:
            score += 12
            explanation.append(f"Volume is {spike:.1f}x the 20-period average.")
        elif spike >= 0.8:
            score += 6
            explanation.append("Volume is near its 20-period average.")
        else:
            risk_flags.append("weak_volume")
            explanation.append("Volume is below its 20-period average.")

    # ---- Structure / volatility (max 20) ---------------------------------
    atr_pct = (atr_value / close * 100) if atr_value is not None and close else None
    if bb_middle is not None and close > bb_middle:
        score += 10
        explanation.append("Price is in the upper half of the Bollinger channel.")
    if atr_pct is not None:
        if 1.0 <= atr_pct <= 6.0:
            score += 10
            explanation.append(f"Volatility is normal (ATR {atr_pct:.1f}% of price).")
        elif atr_pct < 1.0:
            score += 6
            explanation.append(
                f"Low-volatility compression (ATR {atr_pct:.1f}% of price)."
            )
        elif atr_pct > 8.0:
            score += 2
            risk_flags.append("high_volatility")
            explanation.append(f"Volatility is high (ATR {atr_pct:.1f}% of price).")
        else:
            score += 5

    # ---- Penalties --------------------------------------------------------
    if rsi_value is not None and rsi_value > 75:
        score -= 10
        risk_flags.append("rsi_overbought")
        penalties.append(f"RSI is overbought at {rsi_value:.0f} (-10).")
    if ema_20 is not None and ema_20 > 0:
        distance = (close - ema_20) / ema_20 * 100
        if distance > 8.0:
            score -= 10
            risk_flags.append("price_extended")
            penalties.append(
                f"Price is {distance:.1f}% above EMA 20 — extended (-10)."
            )
    if bb_middle is not None and bb_std is not None and bb_std > 0:
        z_score = (close - bb_middle) / bb_std
        if z_score > 2.5:
            score -= 5
            if "price_extended" not in risk_flags:
                risk_flags.append("price_extended")
            penalties.append(f"Price is {z_score:.1f} std above the Bollinger mid (-5).")
    trend_bullish_pre = bool(
        ema_20 is not None
        and ema_50 is not None
        and close > ema_20 > ema_50
        and ema_separation is not None
        and ema_separation > 0.0005
    )
    if trend_bullish_pre and spike is not None and spike < 0.8:
        score -= 5
        penalties.append("Uptrend lacks volume confirmation (-5).")

    score = max(0, min(100, score))

    # ---- States ------------------------------------------------------------
    if trend_bullish_pre:
        trend_state = "bullish"
    elif (
        ema_20 is not None
        and ema_50 is not None
        and close < ema_20 < ema_50
        and ema_separation is not None
        and ema_separation < -0.0005
    ):
        trend_state = "bearish"
    else:
        trend_state = "sideways"

    if rsi_value is None:
        momentum_state = "unknown"
    elif rsi_value >= 70:
        momentum_state = "overbought"
    elif rsi_value <= 30:
        momentum_state = "oversold"
    elif rsi_value >= 55 and (macd_hist or 0) > 0:
        momentum_state = "strong"
    elif rsi_value < 45:
        momentum_state = "weak"
    else:
        momentum_state = "neutral"

    if atr_pct is None:
        volatility_state = "unknown"
    elif atr_pct < 1.0:
        volatility_state = "low"
    elif atr_pct > 10.0:
        volatility_state = "extreme"
    elif atr_pct > 6.0:
        volatility_state = "high"
    else:
        volatility_state = "normal"

    if spike is None:
        volume_state = "unknown"
    elif spike >= 2.0:
        volume_state = "spike"
    elif spike >= 1.2:
        volume_state = "above_average"
    elif spike >= 0.8:
        volume_state = "normal"
    else:
        volume_state = "below_average"

    supports, resistances = support_resistance(frame)

    indicators = {
        "close": close,
        "ema_20": ema_20,
        "ema_50": ema_50,
        "ema_200": ema_200,
        "sma_20": _val(row, "sma_20"),
        "sma_50": _val(row, "sma_50"),
        "rsi_14": rsi_value,
        "macd": _val(row, "macd"),
        "macd_signal": _val(row, "macd_signal"),
        "macd_histogram": macd_hist,
        "atr_14": atr_value,
        "atr_pct": atr_pct,
        "bollinger_upper": _val(row, "bollinger_upper"),
        "bollinger_middle": bb_middle,
        "bollinger_lower": _val(row, "bollinger_lower"),
        "volume_ma_20": _val(row, "volume_ma_20"),
        "volume_spike_ratio": spike,
    }

    return TechnicalAssessment(
        score=score,
        trend_state=trend_state,
        momentum_state=momentum_state,
        volatility_state=volatility_state,
        volume_state=volume_state,
        risk_flags=risk_flags,
        support_levels=supports,
        resistance_levels=resistances,
        explanation=explanation,
        penalties=penalties,
        indicators=indicators,
        timestamp=df["timestamp"].iloc[-1],
    )
