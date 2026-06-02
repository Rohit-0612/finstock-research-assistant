"""Node 3b: News specialist.

Wraps `tools.news.fetch_news`. Decides macro inclusion from the intent and
falls back to free-text search when no tickers are present (sector-level news,
generic India banking news, etc.).
"""
from __future__ import annotations

import logging

from src.schemas import GraphState, Intent, NewsBundle
from src.tools.news import fetch_news

log = logging.getLogger(__name__)


def node_news(state: GraphState) -> dict:
    decision = state.get("guardrail")
    if decision is None:
        return {"news": NewsBundle()}

    include_macro = decision.intent is Intent.MACRO_Q
    free_text = None if decision.tickers else state.get("query")

    try:
        bundle = fetch_news(
            decision.tickers,
            include_macro=include_macro,
            free_text=free_text,
        )
    except Exception as e:
        log.exception("news fetch failed: %s", e)
        bundle = NewsBundle(errors=[f"news pipeline error: {e}"])
    return {"news": bundle}
