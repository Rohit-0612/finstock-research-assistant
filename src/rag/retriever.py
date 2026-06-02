"""Hybrid retriever — BM25 (0.6) + dense (0.4), fused via RRF.

Built on LangChain's EnsembleRetriever, which implements weighted Reciprocal
Rank Fusion (RRF) under the hood. That's exactly the v1 spec — no custom
fusion code, no reranker.

Lazy-loaded:
    * The embedding model (~130MB) and Chroma client only load on the first
      call to `get_retriever()`.
    * Subsequent calls return a cached singleton. Streamlit reruns don't
      re-pay this cost.

If the knowledge base hasn't been ingested yet, `get_retriever()` returns
None and the caller emits a graceful "knowledge base not initialized" note
into the RAGResult.errors list rather than crashing the graph.
"""
from __future__ import annotations

import logging
import pickle
from functools import lru_cache
from typing import Optional

from langchain_chroma import Chroma
from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from src.cache import cached
from src.config import SETTINGS
from src.schemas import RAGChunk, RAGResult

from .ingest import BM25_PATH, COLLECTION_NAME, build_embeddings

log = logging.getLogger(__name__)

TOP_K = 5
BM25_WEIGHT = 0.6
DENSE_WEIGHT = 0.4


def _load_bm25() -> Optional[BM25Retriever]:
    if not BM25_PATH.exists():
        return None
    with BM25_PATH.open("rb") as f:
        raw = pickle.load(f)
    docs = [Document(page_content=r["page_content"], metadata=r["metadata"]) for r in raw]
    retriever = BM25Retriever.from_documents(docs)
    retriever.k = TOP_K
    return retriever


def _load_dense() -> Optional[Chroma]:
    chroma_path = SETTINGS.chroma_dir
    # Empty / missing dir means ingest hasn't been run.
    if not chroma_path.exists() or not any(chroma_path.iterdir()):
        return None
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=build_embeddings(),
        persist_directory=str(chroma_path),
    )


@lru_cache(maxsize=1)
def get_retriever() -> Optional[EnsembleRetriever]:
    """Singleton hybrid retriever, or None if the corpus isn't ingested."""
    bm25 = _load_bm25()
    dense = _load_dense()
    if bm25 is None or dense is None:
        log.warning("RAG retriever not ready: bm25=%s dense=%s", bool(bm25), bool(dense))
        return None
    return EnsembleRetriever(
        retrievers=[bm25, dense.as_retriever(search_kwargs={"k": TOP_K})],
        weights=[BM25_WEIGHT, DENSE_WEIGHT],
    )


@cached(ttl=3600, namespace="rag")
def retrieve(query: str) -> RAGResult:
    """Hybrid retrieve. Cached 1h per spec."""
    retriever = get_retriever()
    if retriever is None:
        return RAGResult(
            query=query,
            chunks=[],
            errors=[
                "knowledge base not ingested — run `python -m src.rag.ingest` "
                "after placing SEBI PDFs in data/knowledge/"
            ],
        )

    try:
        docs = retriever.invoke(query)
    except Exception as e:
        return RAGResult(query=query, chunks=[], errors=[f"retrieve failed: {e}"])

    chunks: list[RAGChunk] = []
    # EnsembleRetriever does not surface fused scores on Documents, so we
    # synthesize a descending pseudo-score from rank (good enough for citations
    # and for downstream sorting; the spec explicitly skips a reranker in v1).
    for rank, d in enumerate(docs[:TOP_K]):
        chunks.append(
            RAGChunk(
                text=d.page_content,
                source=d.metadata.get("source", "unknown"),
                page=d.metadata.get("page"),
                score=1.0 / (rank + 1),
            )
        )

    return RAGResult(query=query, chunks=chunks)
