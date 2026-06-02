"""Sector-overview schema.

Populated by the Market Data agent when the user asks the broad
"which industries are doing well" style question. The basket is
fixed (US SPDR sector ETFs + Indian Nifty sector indices) so the
returns are directly comparable across queries — no LLM call goes
into picking which sectors to include.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SectorPerformance(BaseModel):
    """A single sector's recent performance, normalized for ranking."""

    name: str = Field(description="Human-readable sector name, e.g. 'US — Technology'.")
    ticker: str = Field(description="yfinance symbol used to fetch the data.")
    region: Literal["US", "IN"] = Field(description="Market region.")
    price: Optional[float] = Field(None, description="Latest close.")
    change_1d_pct: Optional[float] = Field(None, description="1-session percent change.")
    change_1w_pct: Optional[float] = Field(None, description="5-session percent change.")
    change_1m_pct: Optional[float] = Field(None, description="~21-session percent change.")


class SectorScan(BaseModel):
    """A ranked snapshot of sector performance across both markets."""

    items: List[SectorPerformance] = Field(default_factory=list)
    as_of: datetime = Field(default_factory=datetime.utcnow)
    errors: List[str] = Field(default_factory=list)
