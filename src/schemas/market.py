"""Market data + technical indicator schemas (Market Data agent, Node 3a)."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from .common import Ticker


class ChartSpec(BaseModel):
    """A Plotly figure as JSON. The frontend hydrates with Plotly.newPlot."""

    title: str = Field(description="Human-readable chart title (rendered above the canvas).")
    kind: Literal["price", "rsi", "macd"] = Field(
        description="Chart family so the frontend can order them and pick layout heights."
    )
    spec: dict[str, Any] = Field(
        description="Plotly figure JSON: {data, layout}. Hydrated client-side."
    )


class TechnicalIndicators(BaseModel):
    """Deterministic indicator values from pandas-ta-classic. No LLM in this path."""

    rsi_14: Optional[float] = Field(None, description="14-period Relative Strength Index.")
    macd: Optional[float] = Field(None, description="MACD line (12,26).")
    macd_signal: Optional[float] = Field(None, description="MACD signal line (9).")
    macd_hist: Optional[float] = Field(None, description="MACD histogram.")
    bb_upper: Optional[float] = Field(None, description="Bollinger upper band (20,2).")
    bb_middle: Optional[float] = Field(None, description="Bollinger middle band (20-SMA).")
    bb_lower: Optional[float] = Field(None, description="Bollinger lower band (20,2).")
    sma_50: Optional[float] = Field(None, description="50-day simple moving average.")
    sma_200: Optional[float] = Field(None, description="200-day simple moving average.")


class MarketSnapshot(BaseModel):
    """Single-ticker market snapshot. Pure JSON; the synthesis agent narrates it."""

    ticker: Ticker
    price: Optional[float] = Field(None, description="Most recent traded price.")
    prev_close: Optional[float] = Field(None, description="Previous session close.")
    change: Optional[float] = Field(None, description="Absolute change vs prev_close.")
    change_pct: Optional[float] = Field(None, description="Percent change vs prev_close.")
    day_low: Optional[float] = None
    day_high: Optional[float] = None
    week_52_low: Optional[float] = None
    week_52_high: Optional[float] = None
    volume: Optional[int] = None
    avg_volume: Optional[int] = Field(None, description="3-month average volume.")
    pe_ratio: Optional[float] = Field(None, description="Trailing P/E.")
    market_cap: Optional[float] = Field(None, description="Market capitalization in native currency.")
    currency: Optional[str] = Field(None, description="ISO currency, e.g. USD, INR.")
    indicators: TechnicalIndicators = Field(default_factory=TechnicalIndicators)
    indicator_readings: list[str] = Field(
        default_factory=list,
        description=(
            "Rule-based plain-language readings of the indicators. Computed "
            "deterministically in Python at fetch time so the synthesis LLM "
            "never has to interpret raw numbers — kills the most common class "
            "of numerical hallucination on free-tier models."
        ),
    )
    charts: list[ChartSpec] = Field(
        default_factory=list,
        description="Plotly figures rendered by the React layer. Empty if no history.",
    )
    source: str = Field(default="yfinance", description="Primary data source used.")
    as_of: datetime = Field(default_factory=datetime.utcnow, description="UTC timestamp of fetch.")
    errors: list[str] = Field(default_factory=list, description="Non-fatal fetch issues, if any.")
