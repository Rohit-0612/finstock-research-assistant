"""Technical indicators — deterministic, no LLM.

Uses pandas-ta-classic (the maintained fork; pandas-ta itself is being
archived). Indicators returned match the spec: RSI(14), MACD(12,26,9),
Bollinger(20,2), SMA(50,200).

Numeric values are coerced to native Python floats so the resulting
MarketSnapshot serializes cleanly through Pydantic / JSON / LangSmith.

This module also owns `interpret_indicators`, a rule-based translator
that turns the numeric panel into one-line plain-language readings. We
keep this step OUT of the LLM on purpose: free-tier models hallucinate
when asked to do arithmetic-on-numbers AND prose-writing in the same
shot. Doing interpretation here means the synthesis LLM only has to
weave already-correct phrases.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd
import pandas_ta_classic as pta

from src.schemas import TechnicalIndicators


def _safe_last(series: pd.Series | None) -> Optional[float]:
    if series is None or series.empty:
        return None
    val = series.iloc[-1]
    if pd.isna(val):
        return None
    return float(val)


def compute_indicators(history: pd.DataFrame) -> TechnicalIndicators:
    """Compute the spec'd indicator panel from an OHLCV DataFrame.

    `history` must contain a 'Close' column (case-sensitive — yfinance default).
    Returns a TechnicalIndicators populated with whatever can be computed given
    the available bar count; short histories simply leave fields None.
    """
    if history is None or history.empty or "Close" not in history.columns:
        return TechnicalIndicators()

    close = history["Close"].dropna()
    if close.empty:
        return TechnicalIndicators()

    rsi = pta.rsi(close, length=14)
    macd_df = pta.macd(close, fast=12, slow=26, signal=9)
    bb_df = pta.bbands(close, length=20, std=2)
    sma_50 = pta.sma(close, length=50)
    sma_200 = pta.sma(close, length=200)

    # pandas-ta-classic column names depend on params; pull by suffix for robustness.
    def _col(df: pd.DataFrame | None, suffix: str) -> pd.Series | None:
        if df is None or df.empty:
            return None
        for c in df.columns:
            if c.startswith(suffix):
                return df[c]
        return None

    return TechnicalIndicators(
        rsi_14=_safe_last(rsi),
        macd=_safe_last(_col(macd_df, "MACD_")),
        macd_signal=_safe_last(_col(macd_df, "MACDs_")),
        macd_hist=_safe_last(_col(macd_df, "MACDh_")),
        bb_upper=_safe_last(_col(bb_df, "BBU_")),
        bb_middle=_safe_last(_col(bb_df, "BBM_")),
        bb_lower=_safe_last(_col(bb_df, "BBL_")),
        sma_50=_safe_last(sma_50),
        sma_200=_safe_last(sma_200),
    )


# ---------------------------------------------------------------------------
# Rule-based interpretation — pure Python, no LLM.
# ---------------------------------------------------------------------------
def _rsi_reading(rsi: float) -> str:
    if rsi < 30:
        return f"RSI {rsi:.0f}: oversold zone (under 30)"
    if rsi < 45:
        return f"RSI {rsi:.0f}: weak, below neutral"
    if rsi <= 55:
        return f"RSI {rsi:.0f}: neutral"
    if rsi <= 70:
        return f"RSI {rsi:.0f}: bullish bias, not yet overbought"
    return f"RSI {rsi:.0f}: overbought zone (over 70)"


def _macd_reading(macd: float, signal: float, hist: float) -> str:
    # Direction comes from the histogram sign + the line-vs-signal relation.
    # We only have the latest scalar, not the prior bar, so we don't claim
    # rising/falling — only above/below and positive/negative.
    if macd > signal and hist > 0:
        return f"MACD {macd:.2f} above signal {signal:.2f}, histogram +{hist:.2f}: bullish posture"
    if macd < signal and hist < 0:
        return f"MACD {macd:.2f} below signal {signal:.2f}, histogram {hist:.2f}: bearish posture"
    # Crossover-in-progress: line on one side of signal, hist near zero.
    return f"MACD {macd:.2f} vs signal {signal:.2f}, histogram {hist:+.2f}: mixed / near crossover"


def _bb_reading(price: float, lower: float, middle: float, upper: float) -> str:
    band_width_pct = ((upper - lower) / middle * 100) if middle else 0.0
    width_note = "wide bands (elevated volatility)" if band_width_pct > 15 else "tight bands (compressed volatility)" if band_width_pct < 6 else "moderate band width"
    if price >= upper:
        return f"Price {price:.2f} above the upper band ({upper:.2f}); {width_note}"
    if price <= lower:
        return f"Price {price:.2f} below the lower band ({lower:.2f}); {width_note}"
    pos = (price - lower) / (upper - lower) if upper > lower else 0.5
    where = "upper half" if pos > 0.55 else "lower half" if pos < 0.45 else "middle"
    return f"Price {price:.2f} in the {where} of the Bollinger range [{lower:.2f}, {upper:.2f}]; {width_note}"


def _sma_reading(price: float, sma_50: Optional[float], sma_200: Optional[float]) -> Optional[str]:
    if sma_50 is None and sma_200 is None:
        return None
    parts = []
    if sma_50 is not None:
        parts.append(f"SMA50 {sma_50:.2f}")
    if sma_200 is not None:
        parts.append(f"SMA200 {sma_200:.2f}")
    panel = ", ".join(parts)
    if sma_50 is not None and sma_200 is not None:
        if price > sma_50 > sma_200:
            stance = "classic uptrend (price > 50 > 200)"
        elif price < sma_50 < sma_200:
            stance = "classic downtrend (price < 50 < 200)"
        elif sma_50 > sma_200 and price < sma_50:
            stance = "long-term uptrend, short-term pullback"
        elif sma_50 < sma_200 and price > sma_50:
            stance = "long-term downtrend, short-term rebound"
        else:
            stance = "mixed trend"
        return f"{panel}: {stance}"
    # Only one available: just describe price-vs-MA.
    ma_val = sma_50 if sma_50 is not None else sma_200
    label = "SMA50" if sma_50 is not None else "SMA200"
    side = "above" if price > ma_val else "below"
    return f"{panel}: price {side} {label}"


def interpret_indicators(
    price: Optional[float],
    ind: TechnicalIndicators,
) -> list[str]:
    """Translate the indicator panel into plain-language one-liners.

    Returns an empty list if no indicators were computable (short history).
    Each line is a complete reading the synthesis LLM can quote as-is — it
    does not need to reinterpret the underlying number.
    """
    readings: list[str] = []

    if ind.rsi_14 is not None:
        readings.append(_rsi_reading(ind.rsi_14))

    if ind.macd is not None and ind.macd_signal is not None and ind.macd_hist is not None:
        readings.append(_macd_reading(ind.macd, ind.macd_signal, ind.macd_hist))

    if (
        price is not None
        and ind.bb_lower is not None
        and ind.bb_middle is not None
        and ind.bb_upper is not None
    ):
        readings.append(_bb_reading(price, ind.bb_lower, ind.bb_middle, ind.bb_upper))

    if price is not None:
        sma_line = _sma_reading(price, ind.sma_50, ind.sma_200)
        if sma_line:
            readings.append(sma_line)

    return readings
