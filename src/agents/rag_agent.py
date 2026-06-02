"""Node 3c: Knowledge-RAG specialist.

Wraps `rag.retriever.retrieve` — hybrid BM25 + dense via EnsembleRetriever
with RRF fusion. Lazy-loaded; first call pays the embedding-model cost.
"""
from __future__ import annotations

import logging

from src.rag.retriever import retrieve
from src.schemas import GraphState, RAGResult

log = logging.getLogger(__name__)


def node_rag(state: GraphState) -> dict:
    query = state.get("query", "")
    if not query:
        return {"rag": RAGResult(query="", chunks=[])}
    try:
        result = retrieve(query)
    except Exception as e:
        log.exception("rag retrieve failed: %s", e)
        result = RAGResult(query=query, chunks=[], errors=[f"retrieve error: {e}"])
    return {"rag": result}
