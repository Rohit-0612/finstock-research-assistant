"""Node 1: combined input guardrail + query analyzer.

A single LCEL chain: prompt | fast_llm.with_structured_output(GuardrailDecision).

Public API:
    * analyze_query(query)  -> GuardrailDecision   (also used by the eval harness)
    * node_guardrail(state) -> dict                (LangGraph node)
"""
from __future__ import annotations

import logging
from functools import lru_cache

from langchain_core.prompts import ChatPromptTemplate

from src.llm import get_fast_llm
from src.prompts.guardrail import GUARDRAIL_SYSTEM_PROMPT
from src.schemas import AgentName, GraphState, GuardrailDecision, Intent

from ._robust_parse import run_structured

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages(
        [
            ("system", GUARDRAIL_SYSTEM_PROMPT),
            ("user", "{query}"),
        ]
    )


def analyze_query(query: str) -> GuardrailDecision:
    """Run Node 1 standalone. Used by the eval harness and graph entry."""
    parsed = run_structured(get_fast_llm(), _prompt(), GuardrailDecision, {"query": query})
    if parsed is not None:
        return parsed
    log.warning("Guardrail parse failed in both strict and repair paths; failing open")
    return GuardrailDecision(
        is_safe=True,
        intent=Intent.UNKNOWN,
        tickers=[],
        agents_needed=[AgentName.RAG],
        reason="guardrail parse unavailable; routed to knowledge base only",
    )


def node_guardrail(state: GraphState) -> dict:
    decision = analyze_query(state["query"])
    return {"guardrail": decision}
