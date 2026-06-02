"""Pydantic schemas — single source of truth for agent I/O contracts."""
from .common import AgentName, Exchange, Intent, Ticker
from .guardrail import GuardrailDecision
from .market import ChartSpec, MarketSnapshot, TechnicalIndicators
from .news import NewsBundle, NewsItem
from .rag import RAGChunk, RAGResult
from .sector import SectorPerformance, SectorScan
from .state import GraphState
from .synthesis import (
    DISCLAIMER,
    Citation,
    Comparison,
    ComparisonItem,
    KeyValue,
    SynthesisOutput,
    Table,
)

__all__ = [
    "AgentName",
    "ChartSpec",
    "Citation",
    "Comparison",
    "ComparisonItem",
    "DISCLAIMER",
    "Exchange",
    "GraphState",
    "GuardrailDecision",
    "Intent",
    "KeyValue",
    "MarketSnapshot",
    "NewsBundle",
    "NewsItem",
    "RAGChunk",
    "RAGResult",
    "SectorPerformance",
    "SectorScan",
    "SynthesisOutput",
    "Table",
    "TechnicalIndicators",
    "Ticker",
]
