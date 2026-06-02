"""Shared enums and primitives used across agent schemas."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Exchange(str, Enum):
    NSE = "NSE"
    BSE = "BSE"
    NYSE = "NYSE"
    NASDAQ = "NASDAQ"
    UNKNOWN = "UNKNOWN"


class Intent(str, Enum):
    PRICE_CHECK = "price_check"
    FULL_ANALYSIS = "full_analysis"
    CONCEPT_Q = "concept_q"
    NEWS_CHECK = "news_check"
    MACRO_Q = "macro_q"
    # User wants the broad "what's working / which sectors are leading"
    # view. No specific tickers in scope; the market specialist responds
    # by fetching a fixed basket of US + Indian sector ETFs/indices and
    # ranking them by recent returns.
    MARKET_OVERVIEW = "market_overview"
    DANGEROUS = "dangerous"
    UNKNOWN = "unknown"


class AgentName(str, Enum):
    MARKET = "market"
    NEWS = "news"
    RAG = "rag"


class Ticker(BaseModel):
    """A single equity identifier resolvable by yfinance."""

    symbol: str = Field(
        description=(
            "Base ticker symbol without exchange suffix, e.g. 'AAPL', 'RELIANCE', "
            "'TCS'. Uppercase. For Indian stocks omit the .NS/.BO suffix here; "
            "the exchange field carries that information."
        )
    )
    exchange: Exchange = Field(
        default=Exchange.UNKNOWN,
        description=(
            "Exchange the ticker trades on. Use NSE for Indian NSE, BSE for "
            "BSE, NYSE/NASDAQ for US. UNKNOWN if cannot be inferred."
        ),
    )

    @property
    def yf_symbol(self) -> str:
        """Yahoo Finance-formatted symbol."""
        if self.exchange is Exchange.NSE:
            return f"{self.symbol}.NS"
        if self.exchange is Exchange.BSE:
            return f"{self.symbol}.BO"
        return self.symbol
