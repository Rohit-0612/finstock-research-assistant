"""LangGraph assembly.

Topology (matches the spec one-to-one):

    START
      |
      v
    guardrail  -- (is_safe=False) ---------------+
      |                                          |
      | (is_safe=True)                           |
      v                                          |
    supervisor                                   |
      |  fanout: list[str] in agents_needed      |
      v                                          |
    [market]  [news]  [rag]   (in parallel)      |
      \\        |       /                          |
       \\       |      /                           v
        +------+-----+----->  synthesis  <--------+
                              |
                              v
                             END

`MemorySaver` keys conversation state by `thread_id`, supplied via
`config={"configurable": {"thread_id": "..."}}` at invoke time.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.agents.guardrail import node_guardrail
from src.agents.market_agent import node_market
from src.agents.news_agent import node_news
from src.agents.rag_agent import node_rag
from src.agents.supervisor import fanout, node_supervisor
from src.agents.synthesis import node_synthesis
from src.schemas import GraphState

log = logging.getLogger(__name__)


def _after_guardrail(state: GraphState) -> str:
    """Short-circuit on dangerous queries — go straight to synthesis for refusal."""
    decision = state.get("guardrail")
    if decision is None or not decision.is_safe:
        return "synthesis"
    return "supervisor"


@lru_cache(maxsize=1)
def build_graph():
    """Build and compile the FinStock graph. Cached singleton."""
    builder = StateGraph(GraphState)

    builder.add_node("guardrail", node_guardrail)
    builder.add_node("supervisor", node_supervisor)
    builder.add_node("market", node_market)
    builder.add_node("news", node_news)
    builder.add_node("rag", node_rag)
    builder.add_node("synthesis", node_synthesis)

    builder.add_edge(START, "guardrail")
    builder.add_conditional_edges(
        "guardrail",
        _after_guardrail,
        {"supervisor": "supervisor", "synthesis": "synthesis"},
    )
    # Fanout: returns a list of node names; LangGraph executes them in parallel
    # and converges at synthesis (which waits for all scheduled predecessors).
    builder.add_conditional_edges(
        "supervisor",
        fanout,
        ["market", "news", "rag", "synthesis"],
    )
    builder.add_edge("market", "synthesis")
    builder.add_edge("news", "synthesis")
    builder.add_edge("rag", "synthesis")
    builder.add_edge("synthesis", END)

    return builder.compile(checkpointer=MemorySaver())


def run(query: str, thread_id: str = "default") -> GraphState:
    """One-shot invocation helper. Streamlit + the eval runner both use this."""
    graph = build_graph()
    return graph.invoke(
        {"query": query, "thread_id": thread_id},
        config={"configurable": {"thread_id": thread_id}},
    )
