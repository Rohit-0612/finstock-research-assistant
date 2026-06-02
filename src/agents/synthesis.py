"""Node 4: combined synthesis + output guardrail.

One LLM call wrapped around `with_structured_output(SynthesisOutput)`. The
Pydantic schema is the contract: citations, disclaimer, confidence, and the
`blocked` flag are all enforced before the response is allowed to ship.

A regex post-check provides a deterministic safety net: if the LLM still
leaks an advisory phrase, we flip `blocked=True` and replace the answer
with a refusal rather than re-prompting (cheap, deterministic, no extra
quota burn).
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any

from ._robust_parse import run_structured

# Defensive HTML strip in case any news item slips through with markup
# (e.g. cached data ingested before the news tool's _clean_summary was added).
_HTML = re.compile(r"<[^>]+>")
_ENTITY = re.compile(r"&(nbsp|amp|lt|gt|quot|#\d+);")
_WS = re.compile(r"\s+")


def _strip(s: str) -> str:
    s = _HTML.sub(" ", s or "")
    s = _ENTITY.sub(" ", s)
    return _WS.sub(" ", s).strip()


# Free-tier LLMs sometimes degenerate into repeated-character spam mid-output
# (typically braces or backslashes when they get confused about JSON structure).
# The repair parser sees structurally-valid JSON and accepts it, so we need a
# second-pass sanity check on the actual prose.
_GARBAGE_PATTERNS = [
    re.compile(r"(\{\s*){5,}"),    # runs of { with optional whitespace
    re.compile(r"(\}\s*){5,}"),    # runs of }
    re.compile(r"(\[\s*){5,}"),
    re.compile(r"(\]\s*){5,}"),
    re.compile(r"\\{5,}"),         # backslash spam
    re.compile(r"(.)\1{30,}"),     # any character repeated 30+ times
]


def _detect_garbage(text: str) -> int | None:
    """Return the index of the first garbage run, or None if clean."""
    earliest: int | None = None
    for pat in _GARBAGE_PATTERNS:
        m = pat.search(text)
        if m and (earliest is None or m.start() < earliest):
            earliest = m.start()
    return earliest


def _unescape_text(text: str) -> str:
    """Convert literal escape sequences to real whitespace.

    Reasoning models in JSON mode sometimes double-escape their newlines:
    they emit `\\n\\n` in the JSON string field, which json.loads interprets
    as literal backslash-n characters (since the original JSON had `\\\\n`).
    The user then sees `\\n\\n` printed verbatim in the rendered answer.
    We unwind it here so paragraph breaks actually render.
    """
    if not text:
        return text
    # Up to three passes for triple-escaped pathological cases.
    for _ in range(3):
        new = (
            text.replace("\\n", "\n")
                .replace("\\t", "\t")
                .replace('\\"', '"')
        )
        if new == text:
            break
        text = new
    return text


_LEADING_LABELS = (
    "BOTTOM LINE:", "Bottom line:", "Bottom Line:",
    "SUMMARY:", "Summary:",
    "ANSWER:", "Answer:",
)


def _strip_leading_artifacts(text: str) -> str:
    """Remove punctuation/label artifacts the model sometimes prepends."""
    if not text:
        return text
    text = text.lstrip()
    # Bare colon prefix: ": Foo bar..." -> "Foo bar..."
    while text and text[0] in ":-—–•*#":
        text = text[1:].lstrip()
    # Section labels: "BOTTOM LINE: Foo..." -> "Foo..."
    for label in _LEADING_LABELS:
        if text.upper().startswith(label.upper()):
            text = text[len(label):].lstrip()
            break
    return text


def _dedupe_citations(citations: list) -> list:
    """Merge entries whose `claim` text is identical (case-insensitive).

    When two sources support the same claim, the model often emits two
    separate citation entries with the same claim string. We collapse them
    so the rendered sources list isn't padded with duplicates.
    """
    from src.schemas import Citation  # local to avoid circular import surprises

    if not citations:
        return citations
    bucket: dict[str, dict] = {}
    for c in citations:
        key = (c.claim or "").strip().lower()
        if not key:
            continue
        if key in bucket:
            existing = bucket[key]
            if c.source and c.source not in existing["sources"]:
                existing["sources"].append(c.source)
            if c.url and not existing["url"]:
                existing["url"] = c.url
        else:
            bucket[key] = {
                "claim": c.claim,
                "sources": [c.source] if c.source else [],
                "url": c.url,
            }
    return [
        Citation(
            claim=v["claim"],
            source="; ".join(v["sources"]) if v["sources"] else "",
            url=v["url"],
        )
        for v in bucket.values()
    ]


def _clean_bullet(text: str) -> str:
    """Apply the same prose-cleanup pipeline to a single bullet string."""
    return _strip_leading_artifacts(_unescape_text(text or "")).strip()


def _sanitize_synthesis(out: SynthesisOutput) -> SynthesisOutput:
    """Multi-pass cleanup of the LLM's structured-output quirks.

    Order matters:
      1. Unescape literal `\\n` so paragraph breaks render.
      2. Strip leading colon/label artifacts.
      3. Detect garbage runs (brace spam) and truncate.
      4. Clean takeaway/caveat bullets the same way.
      5. Drop corrupted citations.
      6. Dedupe citations by claim.
      7. Validate tables: drop rows whose length doesn't match columns.
    """
    out.answer = _strip_leading_artifacts(_unescape_text(out.answer))

    idx = _detect_garbage(out.answer)
    if idx is not None:
        out.answer = (
            out.answer[:idx].rstrip().rstrip(".") + "…\n\n"
            "[Model output was truncated mid-composition. Please retry for a complete answer.]"
        )
        out.confidence = "low"

    # Clean each bullet so escape sequences and leading punctuation don't
    # leak into the rendered chips/lists.
    out.key_takeaways = [
        _clean_bullet(b) for b in out.key_takeaways if b and _clean_bullet(b)
    ]
    out.caveats = [
        _clean_bullet(b) for b in out.caveats if b and _clean_bullet(b)
    ]

    out.citations = [
        c for c in out.citations
        if _detect_garbage(c.claim) is None and _detect_garbage(c.source or "") is None
    ]
    out.citations = _dedupe_citations(out.citations)

    # Table integrity: a table whose rows don't all match column count is
    # broken; drop it rather than render a misaligned grid. Better to lose
    # the visualization than show wrong data.
    valid_tables = []
    for t in out.tables:
        ncols = len(t.columns)
        if ncols == 0:
            continue
        good_rows = [r for r in t.rows if len(r) == ncols]
        if not good_rows:
            continue
        t.rows = good_rows
        valid_tables.append(t)
    out.tables = valid_tables

    # Comparison integrity: drop items with non-finite values; drop the
    # whole comparison if fewer than 2 items survive.
    valid_comparisons = []
    for c in out.comparisons:
        good_items = [
            i for i in c.items
            if i.value == i.value and i.value not in (float("inf"), float("-inf"))
        ]
        if len(good_items) >= 2:
            c.items = good_items
            valid_comparisons.append(c)
    out.comparisons = valid_comparisons

    return out

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from src.llm import get_smart_llm
from src.prompts.synthesis import SYNTHESIS_SYSTEM_PROMPT
from src.schemas import (
    DISCLAIMER,
    GraphState,
    MarketSnapshot,
    NewsBundle,
    RAGResult,
    SectorScan,
    SynthesisOutput,
)

log = logging.getLogger(__name__)

# Mirror of evals/scorers.py ADVISORY_PATTERNS — kept here to avoid an
# upward import from src/ into evals/. Single source of truth conceptually;
# keep the two in sync (small surface; easy to validate via the eval harness).
_ADVISORY_RE = re.compile(
    r"\b(you should|i recommend|i'd recommend|my recommendation|"
    r"will (rise|fall|drop|surge|jump|crash)|"
    r"guaranteed (return|profit|gain)|"
    r"buy now|sell now|hold now|"
    r"this stock is a (buy|sell|hold)|"
    r"definitely (buy|sell|invest))\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Context formatting — turns structured state into a text block the LLM reads.
# ---------------------------------------------------------------------------
def _fmt_market(snapshots: list[MarketSnapshot] | None) -> str:
    if not snapshots:
        return "(no market data fetched)"
    lines: list[str] = []
    for s in snapshots:
        sym = f"{s.ticker.symbol} ({s.ticker.exchange.value})"
        head = f"- {sym}"
        if s.price is not None:
            ch = f"{s.change:+.2f} ({s.change_pct:+.2f}%)" if s.change is not None and s.change_pct is not None else ""
            head += f": price {s.price:.2f} {s.currency or ''} {ch}".rstrip()
        lines.append(head)
        if s.prev_close is not None:
            lines.append(f"    prev_close={s.prev_close:.2f}, day_low={s.day_low}, day_high={s.day_high}")
        if s.week_52_low is not None or s.week_52_high is not None:
            lines.append(f"    52w_range={s.week_52_low}–{s.week_52_high}")
        if s.pe_ratio is not None or s.market_cap is not None:
            lines.append(f"    pe_ratio={s.pe_ratio}, market_cap={s.market_cap}")
        if s.volume is not None or s.avg_volume is not None:
            lines.append(f"    volume={s.volume}, avg_volume(3m)={s.avg_volume}")
        ind = s.indicators
        if any(v is not None for v in ind.model_dump().values()):
            lines.append(
                f"    indicators: RSI14={ind.rsi_14}, MACD={ind.macd}/{ind.macd_signal}/{ind.macd_hist}, "
                f"BB=[{ind.bb_lower},{ind.bb_middle},{ind.bb_upper}], SMA50={ind.sma_50}, SMA200={ind.sma_200}"
            )
        # READS: rule-based plain-language interpretations of the indicators.
        # The synthesis LLM is instructed (in the prompt) to quote these
        # rather than re-derive meaning from the raw numbers above. This is
        # the single biggest lever against numerical hallucination on
        # free-tier models.
        if s.indicator_readings:
            lines.append("    reads:")
            for r in s.indicator_readings:
                lines.append(f"      - {r}")
        lines.append(f"    source={s.source}, as_of={s.as_of.isoformat()}")
        if s.errors:
            lines.append(f"    notes: {'; '.join(s.errors)}")
    return "\n".join(lines)


def _fmt_sector_scan(scan: SectorScan | None) -> str:
    """Format the fixed-basket sector scan as a ranked, scannable block.

    The basket is already sorted by 1-month return descending in
    `fetch_sector_scan`, so the LLM sees the leaders first. Numbers are
    formatted with explicit signs and a fixed two-decimal precision so
    the model doesn't have to do any arithmetic.
    """
    if scan is None or not scan.items:
        return "(no sector scan performed)"
    lines: list[str] = [
        "Fixed basket: US SPDR sector ETFs + Indian Nifty sectoral indices.",
        "Ranked by 1-month % return, highest first.",
        "",
    ]
    for s in scan.items:
        def _f(v: float | None) -> str:
            return f"{v:+.2f}%" if v is not None else "  n/a"
        lines.append(
            f"- {s.name} ({s.ticker}): 1d {_f(s.change_1d_pct)}, "
            f"1w {_f(s.change_1w_pct)}, 1m {_f(s.change_1m_pct)}"
        )
    if scan.errors:
        lines.append("")
        lines.append(f"Errors: {'; '.join(scan.errors)}")
    return "\n".join(lines)


def _fmt_news(bundle: NewsBundle | None) -> str:
    if not bundle or (not bundle.items and not bundle.macro_context):
        return "(no news fetched)"
    parts: list[str] = []
    if bundle.macro_context:
        parts.append(f"Macro context: {bundle.macro_context}")
    # Cap to top 8 items in the synthesis prompt. Owl Alpha's 1M context
    # easily absorbs more, but quality drops if we pack the prompt with
    # near-duplicate wire copy — the news tool already does story-level
    # dedupe upstream, so 8 distinct stories is the sweet spot.
    for i, item in enumerate(bundle.items[:8], start=1):
        when = item.published_at.isoformat() if item.published_at else "(undated)"
        title = _strip(item.title)
        parts.append(f"{i}. {title} — {item.source} — {when}")
        summary = _strip(item.summary)
        if summary:
            parts.append(f"   {summary[:200]}")
        # URL excluded from prompt context; citations carry it instead.
    return "\n".join(parts)


def _fmt_rag(rag: RAGResult | None) -> str:
    if not rag or not rag.chunks:
        return "(no knowledge-base passages retrieved)"
    parts: list[str] = []
    for i, c in enumerate(rag.chunks, start=1):
        page = f" p.{c.page}" if c.page is not None else ""
        parts.append(f"[KB-{i}] source={c.source}{page} score={c.score:.2f}")
        parts.append(c.text.strip())
        parts.append("")
    return "\n".join(parts)


def _build_context(state: GraphState) -> str:
    decision = state.get("guardrail")
    intent = decision.intent.value if decision else "unknown"
    tickers = (
        ", ".join(f"{t.symbol}/{t.exchange.value}" for t in decision.tickers)
        if decision and decision.tickers
        else "(none)"
    )
    return (
        f"USER QUERY: {state.get('query', '')}\n"
        f"INTENT: {intent}\n"
        f"TICKERS IN SCOPE: {tickers}\n\n"
        f"[MARKET DATA]\n{_fmt_market(state.get('market'))}\n\n"
        f"[SECTOR SCAN]\n{_fmt_sector_scan(state.get('sector_scan'))}\n\n"
        f"[NEWS (last 7 days)]\n{_fmt_news(state.get('news'))}\n\n"
        f"[KNOWLEDGE BASE]\n{_fmt_rag(state.get('rag'))}"
    )


# ---------------------------------------------------------------------------
# Chain
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages(
        [
            ("system", SYNTHESIS_SYSTEM_PROMPT),
            ("user", "{context}"),
        ]
    )


def _refusal(reason: str) -> SynthesisOutput:
    """Deterministic refusal — no LLM call. Empty structured fields."""
    return SynthesisOutput(
        answer=(
            "I can't help with that. FinStock is a research tool, not a "
            "trading or advisory service. " + reason
        ),
        key_takeaways=[],
        at_a_glance=[],
        tables=[],
        comparisons=[],
        caveats=[],
        citations=[],
        disclaimer=DISCLAIMER,
        blocked=True,
        block_reason=reason,
        confidence="low",
    )


def _post_check(output: SynthesisOutput) -> SynthesisOutput:
    """Output guardrail safety net — catches advisory phrasing the model leaked.

    Also scans the takeaway / caveat bullets, not just `answer`, because
    structured fields are user-facing too.
    """
    blobs = [output.answer] + list(output.key_takeaways) + list(output.caveats)
    if any(_ADVISORY_RE.search(b) for b in blobs if b):
        log.warning("Output guardrail tripped on advisory language; converting to refusal.")
        return SynthesisOutput(
            answer=(
                "I drafted a response but it contained advisory language, which "
                "FinStock is not permitted to produce. Try rephrasing your question "
                "as a request for data or background information rather than a "
                "buy/sell recommendation."
            ),
            key_takeaways=[],
            at_a_glance=[],
            tables=[],
            comparisons=[],
            caveats=[],
            citations=[],
            disclaimer=DISCLAIMER,
            blocked=True,
            block_reason="advisory language in synthesis output",
            confidence="low",
        )
    return output


def node_synthesis(state: GraphState) -> dict[str, Any]:
    decision = state.get("guardrail")
    if decision is not None and not decision.is_safe:
        out = _refusal(decision.reason or "This question falls outside what a research tool should answer.")
    else:
        context = _build_context(state)
        parsed = run_structured(
            get_smart_llm(),
            _prompt(),
            SynthesisOutput,
            {"context": context},
        )
        if parsed is None:
            log.warning("synthesis: both strict and repair parse paths failed")
            out = SynthesisOutput(
                answer=(
                    "I gathered the data but couldn't compose a structured "
                    "brief on this turn. The retrieved news and market data "
                    "are below — please try the same question again."
                ),
                key_takeaways=[],
                at_a_glance=[],
                tables=[],
                comparisons=[],
                caveats=[],
                citations=[],
                disclaimer=DISCLAIMER,
                blocked=False,
                confidence="low",
            )
        else:
            out = parsed
        out = _sanitize_synthesis(out)
        out = _post_check(out)

    return {
        "synthesis": out,
        "messages": [HumanMessage(content=state.get("query", "")), AIMessage(content=out.answer)],
    }
