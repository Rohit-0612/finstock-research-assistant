"""Sector-overview tool — fixed-basket scan of US + Indian sector indices.

Powered by `yfinance` (no extra API key). We deliberately use a fixed
basket so the returned sectors are directly comparable across calls and
the LLM never has to invent which sectors to fetch.

Cached 15 minutes — sectors move slower than individual tickers, and a
"which industries are doing well" answer doesn't need second-by-second
freshness.

Pure Python, no LLM. The market specialist calls this when the
guardrail emits `Intent.MARKET_OVERVIEW`.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

import yfinance as yf

from src.cache import cached
from src.schemas import SectorPerformance, SectorScan

log = logging.getLogger(__name__)

# US: SPDR Select Sector ETFs — the canonical 11-sector decomposition of
# the S&P 500. Each ETF is liquid and yfinance-reliable.
_US_BASKET: list[tuple[str, str]] = [
    ("XLK", "US — Technology"),
    ("XLF", "US — Financials"),
    ("XLE", "US — Energy"),
    ("XLV", "US — Healthcare"),
    ("XLY", "US — Consumer Discretionary"),
    ("XLP", "US — Consumer Staples"),
    ("XLI", "US — Industrials"),
    ("XLB", "US — Materials"),
    ("XLU", "US — Utilities"),
    ("XLRE", "US — Real Estate"),
    ("XLC", "US — Communication Services"),
]

# India: Nifty sectoral indices. yfinance accepts these with the ^
# prefix. Coverage is good but not all are tracked daily — failures
# attach to SectorScan.errors instead of breaking the whole scan.
_IN_BASKET: list[tuple[str, str]] = [
    ("^NSEBANK", "India — Bank"),
    ("^CNXIT", "India — IT"),
    ("^CNXAUTO", "India — Auto"),
    ("^CNXPHARMA", "India — Pharma"),
    ("^CNXENERGY", "India — Energy"),
    ("^CNXFMCG", "India — FMCG"),
    ("^CNXMETAL", "India — Metals"),
    ("^CNXREALTY", "India — Realty"),
]


def _pct_change(history, lookback_bars: int) -> Optional[float]:
    """% change between the latest close and `lookback_bars` ago. None if short history."""
    if history is None or history.empty:
        return None
    close = history["Close"].dropna()
    if len(close) <= lookback_bars:
        return None
    latest = close.iloc[-1]
    prior = close.iloc[-1 - lookback_bars]
    if not prior:
        return None
    try:
        return float((latest - prior) / prior * 100.0)
    except (TypeError, ZeroDivisionError):
        return None


def _scan_one(symbol: str, name: str, region: str) -> Optional[SectorPerformance]:
    """Fetch 1-month daily history for `symbol` and compute the return panel.

    Returns None on hard failure so the caller can drop the entry. We
    request only 1mo of bars (~21 sessions) — that's enough for the 1d /
    1w / 1m calculations and keeps each call cheap.
    """
    try:
        ticker = yf.Ticker(symbol)
        history = ticker.history(period="3mo", interval="1d")
    except Exception as e:
        log.debug("yfinance sector fetch failed %s: %s", symbol, e)
        return None

    if history is None or history.empty:
        return None

    close = history["Close"].dropna()
    if close.empty:
        return None

    return SectorPerformance(
        name=name,
        ticker=symbol,
        region=region,  # type: ignore[arg-type]
        price=float(close.iloc[-1]),
        change_1d_pct=_pct_change(history, 1),
        change_1w_pct=_pct_change(history, 5),
        change_1m_pct=_pct_change(history, 21),
    )


@cached(ttl=900, namespace="sector")
def fetch_sector_scan() -> SectorScan:
    """Scan the fixed US + India sector baskets. Returns a SectorScan.

    Never raises — individual failures land in `errors`. Items are
    returned sorted by 1-month return descending, which makes the
    downstream synthesis/UX rendering deterministic ("top sector first").
    """
    items: list[SectorPerformance] = []
    errors: list[str] = []

    for symbol, name in _US_BASKET:
        perf = _scan_one(symbol, name, "US")
        if perf is None:
            errors.append(f"{symbol}: no data")
        else:
            items.append(perf)

    for symbol, name in _IN_BASKET:
        perf = _scan_one(symbol, name, "IN")
        if perf is None:
            errors.append(f"{symbol}: no data")
        else:
            items.append(perf)

    # Rank by 1-month return descending; None values sink to the bottom.
    items.sort(
        key=lambda s: (s.change_1m_pct is None, -(s.change_1m_pct or 0.0)),
    )

    return SectorScan(items=items, as_of=datetime.utcnow(), errors=errors)
