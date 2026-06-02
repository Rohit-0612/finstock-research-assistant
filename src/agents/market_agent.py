"""Node 3a: Market Data specialist.

Pure Python — no LLM. Two responsibilities:
  1. Per-ticker snapshots via `tools.market.fetch_market_snapshot` for
     any tickers in the routing plan.
  2. Fixed-basket sector scan via `tools.sector.fetch_sector_scan` when
     the guardrail emits Intent.MARKET_OVERVIEW (the "which industries
     are doing well" path).

Both paths can fire on the same turn — a query like "How are tech
sectors doing and what about NVDA?" yields one ticker snapshot AND
the sector scan. Each result lands in its own GraphState key so the
synthesis node sees them as separate context blocks.
"""
from __future__ import annotations

import logging

from src.schemas import GraphState, Intent
from src.tools.market import fetch_market_snapshot
from src.tools.sector import fetch_sector_scan

log = logging.getLogger(__name__)


def node_market(state: GraphState) -> dict:
    decision = state.get("guardrail")
    if decision is None:
        return {"market": []}

    snapshots = []
    for ticker in decision.tickers:
        try:
            snapshots.append(fetch_market_snapshot(ticker))
        except Exception as e:
            log.exception("market fetch failed for %s: %s", ticker.symbol, e)

    result: dict = {"market": snapshots}

    # Sector-overview path. The basket is fixed (US SPDR + Indian Nifty
    # sectoral indices) so the LLM never has to invent which sectors to
    # query. Cached 15min upstream — repeat queries are cheap.
    if decision.intent is Intent.MARKET_OVERVIEW:
        try:
            result["sector_scan"] = fetch_sector_scan()
        except Exception as e:
            log.exception("sector scan failed: %s", e)

    return result
