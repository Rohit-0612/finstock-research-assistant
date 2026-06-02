"""Final synthesis + output-guardrail schema (Node 4).

The schema is the contract. It encodes the editorial layout of the brief
(takeaways → glance → analysis → tables → bars → caveats) so the LLM
must identify visualizable claims and structure-of-the-answer choices
in the SAME call that writes the prose. That means no drift between
what the prose says and what the visuals show, and no second model
call (which would double quota burn on free tier).
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, Field

DISCLAIMER = (
    "This is research, not financial advice. Data is point-in-time and may be "
    "stale. Verify with your broker before any decision."
)


class Citation(BaseModel):
    """A single source citation referenced in the synthesized answer."""

    claim: str = Field(description="The specific factual claim being attributed.")
    source: str = Field(description="Source name (yfinance / Finnhub / FRED / news domain / SEBI doc).")
    url: str | None = Field(None, description="Direct URL when available.")


class KeyValue(BaseModel):
    """One cell in the at-a-glance stat grid (compact, scannable)."""

    label: str = Field(description="Short label, e.g. 'Price', 'RSI', 'P/E'.")
    value: str = Field(description="The value as a display string, e.g. '$308.33', '78', '37.3'.")
    sub: str | None = Field(
        None,
        description="Optional sub-line for context, e.g. '-0.16% today', 'overbought'.",
    )


class Table(BaseModel):
    """A proper data table — for sector comparisons, multi-ticker breakdowns, etc.

    The LLM emits this when there are 3+ rows of structured data that read
    better as a grid than as prose. Cells are strings so the LLM can format
    numbers/currency/percent however the row demands.
    """

    title: str = Field(description="Table title; serves as caption.")
    columns: List[str] = Field(description="Column headers.")
    rows: List[List[str]] = Field(
        description="Row data; len(row) MUST equal len(columns)."
    )
    note: str | None = Field(
        None,
        description="Optional one-line footnote, may include [n] citation markers.",
    )


class ComparisonItem(BaseModel):
    """One bar in a horizontal-bar comparison."""

    label: str = Field(description="What's being compared, e.g. 'HDFC Bank'.")
    value: float = Field(description="Numeric value used for bar length.")
    unit: str | None = Field(
        None,
        description="Display unit suffix, e.g. '%', 'B', 'M', '$T'. None means raw number.",
    )


class Comparison(BaseModel):
    """A horizontal bar mini-chart, for visualising 2-6 comparable values."""

    title: str = Field(description="Chart title.")
    items: List[ComparisonItem] = Field(
        description="2-6 items. More than 6 belongs in a Table instead."
    )
    note: str | None = Field(
        None,
        description="Optional one-line caption; may include [n] markers.",
    )


class SynthesisOutput(BaseModel):
    """Final user-facing answer. Single LLM call produces this whole object.

    The schema is the editorial layout: forcing the LLM to identify
    takeaways/glance/tables/comparisons/caveats in the same call as the
    prose guarantees the visuals come from the same evidence the prose
    cites (no drift) and keeps quota at one LLM call per query.
    """

    # ---- Hero blocks (read first, scan-friendly) -----------------------
    key_takeaways: List[str] = Field(
        default_factory=list,
        description=(
            "3-5 punchy bullet points landing the main findings first. Each "
            "bullet is one short sentence (<= 20 words). Include [n] markers "
            "where the bullet asserts a fact. Empty for refusals or pure "
            "concept questions."
        ),
    )
    at_a_glance: List[KeyValue] = Field(
        default_factory=list,
        description=(
            "Compact stat grid (3-6 cells) — populated when a ticker is in "
            "scope and key numbers exist. Empty for concept/news-only/refusal "
            "queries."
        ),
    )

    # ---- Body ----------------------------------------------------------
    answer: str = Field(
        description=(
            "Connective prose that ties the takeaways and visuals together. "
            "SHORTER than before because takeaways/glance/tables now carry "
            "most of the structured content — aim for 2-4 short paragraphs. "
            "Must reference data via [n] citations, must NOT contain "
            "predictive ('will rise', 'should buy') or advisory language."
        )
    )

    # ---- Optional visualizations ---------------------------------------
    tables: List[Table] = Field(
        default_factory=list,
        description=(
            "Tables for structured comparisons (sector breakdowns, "
            "multi-ticker metrics, top-news digests). Populate when 3+ rows "
            "of structured data exist. Empty when nothing tabular is in scope."
        ),
    )
    comparisons: List[Comparison] = Field(
        default_factory=list,
        description=(
            "Horizontal-bar mini-charts for 2-6 comparable values "
            "(e.g. market caps across banks, P/E ratios across peers). Empty "
            "when no comparable numbers are in scope."
        ),
    )
    caveats: List[str] = Field(
        default_factory=list,
        description=(
            "What we don't know / what the data didn't cover / conflicting "
            "signals. 1-4 bullets. Honesty here is a feature."
        ),
    )

    # ---- Audit / safety ------------------------------------------------
    citations: List[Citation] = Field(
        default_factory=list,
        description="One citation per non-trivial factual claim. Empty only for refusal answers.",
    )
    disclaimer: str = Field(
        default=DISCLAIMER,
        description="Mandatory disclaimer. Always include the default string.",
    )
    data_as_of: datetime = Field(
        default_factory=datetime.utcnow,
        description="UTC timestamp shown to user as 'data as of'.",
    )
    blocked: bool = Field(
        default=False,
        description="True if output guardrail caught advisory language; answer becomes a refusal.",
    )
    block_reason: str | None = Field(
        None, description="Populated when blocked is True."
    )
    confidence: Literal["low", "medium", "high"] = Field(
        default="medium",
        description="Self-assessed confidence given source coverage; not a price prediction.",
    )
