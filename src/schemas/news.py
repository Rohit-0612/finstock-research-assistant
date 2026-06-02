"""News agent schemas (Node 3b)."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class NewsItem(BaseModel):
    """A single news article reference."""

    title: str
    summary: str = Field(description="One-paragraph summary or article snippet.")
    url: str
    source: str = Field(description="Publisher domain or feed name.")
    published_at: Optional[datetime] = None
    tickers_mentioned: List[str] = Field(default_factory=list)


class NewsBundle(BaseModel):
    """Last-7-days news aggregated for the query."""

    items: List[NewsItem] = Field(default_factory=list)
    macro_context: Optional[str] = Field(
        None,
        description="Brief macro backdrop (rates, inflation prints, etc.) from FRED or news.",
    )
    sector_context: Optional[str] = Field(
        None, description="Sector-level news affecting the named tickers."
    )
    as_of: datetime = Field(default_factory=datetime.utcnow)
    errors: list[str] = Field(default_factory=list)
