"""Knowledge-RAG agent schemas (Node 3c)."""
from __future__ import annotations

from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, Field


class RAGChunk(BaseModel):
    """A retrieved passage from the investor-education corpus."""

    text: str
    source: str = Field(description="Document filename or URL of origin.")
    page: int | None = Field(None, description="Page number in source PDF, if applicable.")
    score: float = Field(description="Fused RRF score; higher is better.")


class RAGResult(BaseModel):
    """Hybrid retrieval result. BM25 (0.6) + dense (0.4), fused via RRF."""

    query: str
    chunks: List[RAGChunk] = Field(default_factory=list)
    method: Literal["hybrid_rrf"] = "hybrid_rrf"
    as_of: datetime = Field(default_factory=datetime.utcnow)
    errors: list[str] = Field(default_factory=list)
