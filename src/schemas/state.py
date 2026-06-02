"""LangGraph state container. TypedDict because LangGraph reads keys directly."""
from __future__ import annotations

from typing import Annotated, List, Optional, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from .guardrail import GuardrailDecision
from .market import MarketSnapshot
from .news import NewsBundle
from .rag import RAGResult
from .sector import SectorScan
from .synthesis import SynthesisOutput


class GraphState(TypedDict, total=False):
    """Mutable state passed between LangGraph nodes.

    Fields written by parallel specialists must be safe to merge; we keep them
    as separate keys (no shared list) so reducers are unnecessary. `messages`
    uses the standard `add_messages` reducer so MemorySaver works out of the box.
    """

    # Input
    query: str
    thread_id: str

    # Conversation memory (LangGraph + MemorySaver)
    messages: Annotated[List[AnyMessage], add_messages]

    # Node 1 output
    guardrail: Optional[GuardrailDecision]

    # Node 3 outputs (parallel specialists — each writes its own key)
    market: Optional[List[MarketSnapshot]]  # one per ticker
    sector_scan: Optional[SectorScan]  # populated on market_overview intent
    news: Optional[NewsBundle]
    rag: Optional[RAGResult]

    # Node 4 output
    synthesis: Optional[SynthesisOutput]
