"""Indicator calculations (Phase 4).

Deterministic pandas implementations — normal code, never AI (core product
philosophy: data first, AI second). All functions take an OHLCV DataFrame
with columns [timestamp, open, high, low, close, volume] sorted ascending.

Conventions:
  * EMA: span-based, adjust=False (standard charting EMA).
  * RSI 14: Wilder smoothing (ewm alpha=1/14). Edge cases: no losses -> 100,
    no gains and no losses -> 50.
  * ATR 14: Wilder smoothing of True Range.
  * Bollinger 20/2: population std (ddof=0), as used by charting platforms.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_CANDLES = 30  # below this, indicators are too unreliable to score


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window=window).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()

    result = pd.Series(np.nan, index=close.index, dtype=float)
    both_zero = (avg_gain == 0) & (avg_loss == 0)
    no_loss = (avg_loss == 0) & (avg_gain > 0)
    normal = avg_loss > 0
    rs = avg_gain[normal] / avg_loss[normal]
    result[normal] = 100 - 100 / (1 + rs)
    result[no_loss] = 100.0
    result[both_zero] = 50.0
    result.iloc[: period] = np.nan  # warm-up period is unreliable
    return result


def macd(close: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    macd_line = ema(close, 12) - ema(close, 26)
    signal = macd_line.ewm(span=9, adjust=False).mean()
    return macd_line, signal, macd_line - signal


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = df["close"].shift(1)
    true_range = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return true_range.ewm(alpha=1 / period, adjust=False).mean()


def bollinger(
    close: pd.Series, window: int = 20, num_std: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    middle = sma(close, window)
    std = close.rolling(window=window).std(ddof=0)
    return middle + num_std * std, middle, middle - num_std * std, std


def compute_indicator_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Returns df extended with all Phase 4 indicator columns.
    Columns needing more history than available stay NaN — never invented."""
    out = df.copy()
    close = out["close"].astype(float)
    volume = out["volume"].astype(float)
    count = len(out)

    out["ema_20"] = ema(close, 20) if count >= 20 else np.nan
    out["ema_50"] = ema(close, 50) if count >= 50 else np.nan
    out["ema_200"] = ema(close, 200) if count >= 200 else np.nan
    out["sma_20"] = sma(close, 20)
    out["sma_50"] = sma(close, 50)
    out["rsi_14"] = rsi(close)
    macd_line, macd_sig, macd_hist = macd(close)
    out["macd"] = macd_line
    out["macd_signal"] = macd_sig
    out["macd_histogram"] = macd_hist
    out["atr_14"] = atr(out)
    upper, middle, lower, std = bollinger(close)
    out["bollinger_upper"] = upper
    out["bollinger_middle"] = middle
    out["bollinger_lower"] = lower
    out["bollinger_std"] = std
    out["volume_ma_20"] = sma(volume, 20)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = volume / out["volume_ma_20"]
    out["volume_spike_ratio"] = ratio.replace([np.inf, -np.inf], np.nan)
    return out


def support_resistance(
    df: pd.DataFrame, windows: tuple[int, ...] = (20, 60)
) -> tuple[list[float], list[float]]:
    """MVP levels: rolling extremes over recent windows (deduplicated).
    Proper swing/liquidity structure arrives in a later phase."""
    supports: list[float] = []
    resistances: list[float] = []
    for window in windows:
        tail = df.tail(window)
        if tail.empty:
            continue
        low = float(tail["low"].min())
        high = float(tail["high"].max())
        if all(abs(low - s) / max(low, 1e-12) > 0.001 for s in supports):
            supports.append(low)
        if all(abs(high - r) / max(high, 1e-12) > 0.001 for r in resistances):
            resistances.append(high)
    return sorted(supports), sorted(resistances, reverse=True)
