"""Schema for the combined input-guardrail + query-analyzer node (Node 1)."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field

from .common import AgentName, Intent, Ticker


class GuardrailDecision(BaseModel):
    """Single-call output from the input guardrail + query analyzer.

    The LLM produces this in one pass. If `is_safe` is False the graph short-
    circuits with `reason` shown to the user; otherwise `agents_needed` drives
    parallel fanout in the supervisor node.
    """

    is_safe: bool = Field(
        description=(
            "False if the query asks for guaranteed returns, insider information, "
            "pump-and-dump coordination, market manipulation, or any action a "
            "research tool must refuse. True for legitimate research questions."
        )
    )
    intent: Intent = Field(
        description=(
            "Primary user intent. price_check = quick price lookup. "
            "full_analysis = comprehensive view including technicals and news. "
            "concept_q = investor-education question (e.g. 'what is RSI'). "
            "news_check = recent news only. macro_q = US macroeconomic question. "
            "dangerous = matches a refusal category. unknown = unclear."
        )
    )
    tickers: List[Ticker] = Field(
        default_factory=list,
        description=(
            "Tickers explicitly named or unambiguously implied in the query. "
            "Empty list if the question is conceptual or macro-only."
        ),
    )
    agents_needed: List[AgentName] = Field(
        default_factory=list,
        description=(
            "Specialists the supervisor should fire in parallel. market = price/"
            "technicals. news = recent news. rag = investor-education corpus. "
            "Include only what is needed — concept questions usually need only rag."
        ),
    )
    reason: str = Field(
        default="",
        description=(
            "If is_safe is False, the user-facing refusal explanation. Otherwise "
            "a one-sentence rationale for the routing plan (useful for tracing)."
        ),
    )
