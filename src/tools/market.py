"""Market Data tool — yfinance primary, nsepython fallback.

Per spec: pure Python, no LLM. Returns a structured MarketSnapshot. The
synthesis agent later turns this into prose; this module only fetches and
shapes.

Reliability strategy:
    * yfinance covers US natively and India via `.NS` / `.BO` suffixes.
    * For NSE intraday, yfinance occasionally lags or 404s. We retry via
      nsepython once before giving up — most days yfinance is fine, but the
      fallback is cheap insurance during NSE outages.
    * 5-minute disk cache per spec, keyed on the Yahoo-formatted symbol.
    * Errors are surfaced via MarketSnapshot.errors rather than raised, so a
      multi-ticker query degrades gracefully instead of failing whole-graph.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential

from src.cache import cached
from src.schemas import ChartSpec, Exchange, MarketSnapshot, Ticker

from .charts import build_charts
from .indicators import compute_indicators, interpret_indicators

log = logging.getLogger(__name__)

# 6mo of daily bars is enough for 200-SMA and Bollinger; bumping to 1y keeps
# the 200-SMA stable on freshly-listed tickers.
_HISTORY_PERIOD = "1y"
_HISTORY_INTERVAL = "1d"


def _to_float(x: Any) -> float | None:
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    if v != v:  # NaN
        return None
    return v


def _to_int(x: Any) -> int | None:
    v = _to_float(x)
    return int(v) if v is not None else None


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=0.5, max=2))
def _yf_fetch(symbol: str) -> dict:
    """Fetch yfinance info + history with one retry on transient failures."""
    t = yf.Ticker(symbol)
    info = t.info or {}
    history = t.history(period=_HISTORY_PERIOD, interval=_HISTORY_INTERVAL)
    return {"info": info, "history": history}


def _nse_fallback(symbol: str) -> dict | None:
    """nsepython fallback for NSE-only fields. Imports lazily — heavy module."""
    try:
        from nsepython import nse_eq  # type: ignore
    except Exception as e:
        log.debug("nsepython unavailable: %s", e)
        return None
    try:
        return nse_eq(symbol)
    except Exception as e:
        log.warning("nsepython failed for %s: %s", symbol, e)
        return None


@cached(ttl=300, namespace="market")
def fetch_market_snapshot(ticker: Ticker) -> MarketSnapshot:
    """Return a fully-populated MarketSnapshot for `ticker`.

    Always returns a MarketSnapshot — never raises. If everything fails, the
    snapshot has all-None numeric fields and a populated `errors` list.
    """
    symbol = ticker.yf_symbol
    errors: list[str] = []
    info: dict = {}
    history = None

    try:
        data = _yf_fetch(symbol)
        info = data["info"]
        history = data["history"]
    except Exception as e:
        errors.append(f"yfinance failed: {e}")
        log.warning("yfinance failed for %s: %s", symbol, e)

    # NSE-specific fallback only when yfinance returned nothing useful.
    needs_fallback = (
        ticker.exchange is Exchange.NSE
        and (not info or info.get("regularMarketPrice") is None)
    )
    if needs_fallback:
        nse = _nse_fallback(ticker.symbol)
        if nse and isinstance(nse, dict):
            price_info = nse.get("priceInfo", {})
            if price_info:
                info.setdefault("regularMarketPrice", price_info.get("lastPrice"))
                info.setdefault("previousClose", price_info.get("previousClose"))
                info.setdefault("dayHigh", price_info.get("intraDayHighLow", {}).get("max"))
                info.setdefault("dayLow", price_info.get("intraDayHighLow", {}).get("min"))
                info.setdefault("currency", "INR")
                errors.append("price filled from nsepython fallback")

    price = _to_float(info.get("regularMarketPrice")) or _to_float(info.get("currentPrice"))
    prev_close = _to_float(info.get("previousClose")) or _to_float(info.get("regularMarketPreviousClose"))
    change = price - prev_close if price is not None and prev_close is not None else None
    change_pct = (change / prev_close * 100) if change is not None and prev_close else None

    import pandas as _pd

    history_df = history if history is not None else _pd.DataFrame()
    indicators = compute_indicators(history_df)
    # Rule-based readings happen here, at fetch time, so the synthesis LLM
    # never has to interpret raw numbers. See indicators.interpret_indicators.
    indicator_readings = interpret_indicators(price, indicators)

    # Build Plotly chart specs from the same history we already paid to fetch.
    # If history is empty (e.g. yfinance outage), charts is just an empty list.
    try:
        chart_dicts = build_charts(history_df, ticker.symbol)
        charts = [ChartSpec(**c) for c in chart_dicts]
    except Exception as e:
        log.warning("chart build failed for %s: %s", symbol, e)
        charts = []

    return MarketSnapshot(
        ticker=ticker,
        price=price,
        prev_close=prev_close,
        change=change,
        change_pct=change_pct,
        day_low=_to_float(info.get("dayLow")),
        day_high=_to_float(info.get("dayHigh")),
        week_52_low=_to_float(info.get("fiftyTwoWeekLow")),
        week_52_high=_to_float(info.get("fiftyTwoWeekHigh")),
        volume=_to_int(info.get("regularMarketVolume") or info.get("volume")),
        avg_volume=_to_int(info.get("averageVolume") or info.get("averageDailyVolume3Month")),
        pe_ratio=_to_float(info.get("trailingPE")),
        market_cap=_to_float(info.get("marketCap")),
        currency=info.get("currency"),
        indicators=indicators,
        indicator_readings=indicator_readings,
        charts=charts,
        source="yfinance" if not needs_fallback or "nsepython" not in " ".join(errors) else "yfinance+nsepython",
        as_of=datetime.utcnow(),
        errors=errors,
    )
