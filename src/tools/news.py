"""News tool — Finnhub + Google News RSS + FRED.

Routing:
    * US tickers (NYSE/NASDAQ/UNKNOWN)  -> Finnhub company-news (auth'd, fast).
    * Indian tickers (NSE/BSE)         -> Google News RSS (keyless, free).
    * include_macro=True               -> FRED key macro series (FEDFUNDS,
                                          CPIAUCSL, UNRATE) summarized in one line.

All sources collapsed into NewsBundle.items so downstream synthesis sees a
uniform shape. 30-minute disk cache per spec.

The function never raises; failures attach to NewsBundle.errors so a single
broken source doesn't kill the whole graph.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Iterable

from src.cache import cached
from src.config import SETTINGS
from src.schemas import Exchange, NewsBundle, NewsItem, Ticker

# Google News RSS wraps each summary in HTML. Strip tags + entities so the
# synthesis LLM sees clean prose instead of ~500 chars of <a> + <font> junk.
_HTML_TAG = re.compile(r"<[^>]+>")
_HTML_ENTITY = re.compile(r"&(nbsp|amp|lt|gt|quot|#\d+);")
_WS = re.compile(r"\s+")


def _clean_summary(s: str) -> str:
    if not s:
        return ""
    s = _HTML_TAG.sub(" ", s)
    s = _HTML_ENTITY.sub(" ", s)
    s = _WS.sub(" ", s).strip()
    return s

log = logging.getLogger(__name__)

_MAX_PER_SOURCE = 8  # cap context size for the synthesis prompt
_LOOKBACK_DAYS = 7
_TITLE_SIM_THRESHOLD = 0.55  # trigram-Jaccard cutoff for story-level dedupe


def _title_trigrams(title: str) -> set[str]:
    """Character-trigram set for fuzzy title matching.

    Picks up near-duplicate headlines that differ only in word order or
    minor wording — the typical signature of two outlets running the same
    wire story.
    """
    s = re.sub(r"[^a-z0-9 ]", "", (title or "").lower())
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) < 3:
        return set()
    return {s[i : i + 3] for i in range(len(s) - 2)}


def _is_dup_story(title: str, seen_grams: list[set[str]]) -> bool:
    """True if `title` is a near-duplicate of any title we've already kept."""
    grams = _title_trigrams(title)
    if not grams:
        return False
    for prev in seen_grams:
        if not prev:
            continue
        union = len(grams | prev)
        if not union:
            continue
        if len(grams & prev) / union >= _TITLE_SIM_THRESHOLD:
            return True
    seen_grams.append(grams)
    return False


# ---------------------------------------------------------------------------
# Finnhub (US)
# ---------------------------------------------------------------------------
def _finnhub_company_news(symbol: str) -> list[NewsItem]:
    if not SETTINGS.finnhub_api_key:
        return []
    try:
        import finnhub  # type: ignore
    except ImportError:
        log.warning("finnhub-python not installed; skipping US news")
        return []

    client = finnhub.Client(api_key=SETTINGS.finnhub_api_key)
    today = datetime.now(timezone.utc).date()
    frm = (today - timedelta(days=_LOOKBACK_DAYS)).isoformat()
    to = today.isoformat()
    try:
        raw = client.company_news(symbol, _from=frm, to=to) or []
    except Exception as e:
        log.warning("Finnhub company_news failed for %s: %s", symbol, e)
        return []

    items: list[NewsItem] = []
    for r in raw[:_MAX_PER_SOURCE]:
        published = None
        if r.get("datetime"):
            try:
                published = datetime.fromtimestamp(r["datetime"], tz=timezone.utc)
            except Exception:
                published = None
        items.append(
            NewsItem(
                title=r.get("headline", "(no title)"),
                summary=r.get("summary", "") or "",
                url=r.get("url", ""),
                source=r.get("source", "Finnhub"),
                published_at=published,
                tickers_mentioned=[symbol],
            )
        )
    return items


# ---------------------------------------------------------------------------
# Google News RSS (Indian + global keyless fallback)
# ---------------------------------------------------------------------------
def _google_rss(query: str, *, region: str = "IN") -> list[NewsItem]:
    try:
        import feedparser  # type: ignore
    except ImportError:
        log.warning("feedparser not installed; skipping RSS news")
        return []

    hl, gl, ceid = ("en-IN", "IN", "IN:en") if region == "IN" else ("en-US", "US", "US:en")
    q = urllib.parse.quote_plus(query)
    url = f"https://news.google.com/rss/search?q={q}&hl={hl}&gl={gl}&ceid={ceid}"
    try:
        feed = feedparser.parse(url)
    except Exception as e:
        log.warning("Google RSS failed for %s: %s", query, e)
        return []

    items: list[NewsItem] = []
    for entry in feed.entries[:_MAX_PER_SOURCE]:
        published = None
        if getattr(entry, "published_parsed", None):
            import time as _time
            try:
                published = datetime.fromtimestamp(_time.mktime(entry.published_parsed), tz=timezone.utc)
            except Exception:
                published = None
        items.append(
            NewsItem(
                title=_clean_summary(getattr(entry, "title", "(no title)")),
                summary=_clean_summary(getattr(entry, "summary", "")),
                url=getattr(entry, "link", ""),
                source=getattr(getattr(entry, "source", None), "title", "Google News"),
                published_at=published,
                tickers_mentioned=[],
            )
        )
    return items


# ---------------------------------------------------------------------------
# FRED macro
# ---------------------------------------------------------------------------
_FRED_SERIES = {
    "FEDFUNDS": "US Fed funds effective rate (%)",
    "CPIAUCSL": "US CPI (all urban consumers, index)",
    "UNRATE": "US unemployment rate (%)",
}


def _fred_macro_summary() -> str | None:
    if not SETTINGS.fred_api_key:
        return None
    try:
        from fredapi import Fred  # type: ignore
    except ImportError:
        log.warning("fredapi not installed; skipping macro")
        return None

    fred = Fred(api_key=SETTINGS.fred_api_key)
    parts: list[str] = []
    for sid, label in _FRED_SERIES.items():
        try:
            series = fred.get_series_latest_release(sid)
            if series is None or series.empty:
                continue
            last_val = series.dropna().iloc[-1]
            last_date = series.dropna().index[-1].date().isoformat()
            parts.append(f"{label}: {last_val:.2f} ({last_date})")
        except Exception as e:
            log.debug("FRED %s failed: %s", sid, e)
    return " | ".join(parts) if parts else None


# ---------------------------------------------------------------------------
# Public entry
# ---------------------------------------------------------------------------
def _is_us(ticker: Ticker) -> bool:
    return ticker.exchange in (Exchange.NYSE, Exchange.NASDAQ, Exchange.UNKNOWN)


def _query_for_indian(ticker: Ticker) -> str:
    """Build a Google News query that biases toward the listed company."""
    return f'"{ticker.symbol}" stock OR shares NSE'


# Long natural-language questions confuse Google News RSS. We strip filler
# words and keep the most content-bearing terms so the search behaves like
# a human typing keywords into the news box.
_STOPWORDS = frozenset(
    """
    a an the and or of for from in on to at by as is are was were be been being
    do does did doing have has had having i we you they it our my your their
    its his her them this that these those there here what which who whom whose
    when where why how should could would shall will may might can must
    if then else than too very just any some all both each every other another
    me us him own same so such only over under between among into within without
    invest investing investor portfolio research today now currently latest impact
    going price prices stock stocks market markets domain domains share shares
    refrain ourselves yourself himself herself themselves please tell give show
    about regarding concerning sector sectors industry industries company companies
    risky safe good bad better worse worth recommend recommendation analyse analyze
    """.split()
)


def _extract_search_terms(text: str, max_terms: int = 6) -> str:
    """Turn 'what is the impact of US and Iran war on stock prices...' into
    'US Iran war stock prices'. Preserves casing so proper nouns stand out."""
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", text)
    keep: list[str] = []
    seen: set[str] = set()
    for w in words:
        low = w.lower()
        if low in _STOPWORDS or len(low) < 2:
            continue
        if low in seen:
            continue
        seen.add(low)
        keep.append(w)
        if len(keep) >= max_terms:
            break
    return " ".join(keep) if keep else text.strip()


def _key_for_cache(tickers: tuple, include_macro: bool, free_text: str | None) -> tuple:
    """Hashable cache key — diskcache wrapper handles the rest."""
    return tuple(sorted(tickers)), include_macro, free_text or ""


@cached(ttl=1800, namespace="news")
def fetch_news(
    tickers: Iterable[Ticker],
    *,
    include_macro: bool = False,
    free_text: str | None = None,
) -> NewsBundle:
    """Aggregate news for a query.

    Args:
        tickers: tickers extracted by the guardrail node.
        include_macro: pull FRED key macro series.
        free_text: optional free-text query (used when no tickers — e.g.
            "Latest banking sector news in India").
    """
    tickers = list(tickers)
    items: list[NewsItem] = []
    errors: list[str] = []

    for t in tickers:
        try:
            if _is_us(t):
                items.extend(_finnhub_company_news(t.symbol))
            else:
                items.extend(_google_rss(_query_for_indian(t), region="IN"))
        except Exception as e:
            errors.append(f"{t.symbol}: {e}")

    if free_text and not tickers:
        region = "IN" if any(w in free_text.lower() for w in ("india", "nse", "bse", "sensex", "nifty")) else "US"
        terms = _extract_search_terms(free_text)
        # Bias the result set toward equity-market coverage so a question
        # like "Iran war" lands financial-news headlines rather than general
        # geopolitical wire stories.
        search = f"{terms} stocks" if "stock" not in terms.lower() else terms
        items.extend(_google_rss(search, region=region))

    macro = _fred_macro_summary() if include_macro else None

    # Two-stage dedupe: URL first (cheap), then story-level on titles.
    # URL dedupe alone leaves the same wire story repeated under different
    # publisher URLs; trigram-Jaccard on titles collapses those into one.
    # Sort newest-first so the surviving copy is the freshest version.
    items.sort(key=lambda it: it.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

    seen_urls: set[str] = set()
    seen_grams: list[set[str]] = []
    deduped: list[NewsItem] = []
    for it in items:
        if it.url and it.url in seen_urls:
            continue
        if _is_dup_story(it.title, seen_grams):
            continue
        if it.url:
            seen_urls.add(it.url)
        deduped.append(it)

    return NewsBundle(
        items=deduped[: _MAX_PER_SOURCE * 3],
        macro_context=macro,
        sector_context=None,  # filled later when sector RAG is wired
        as_of=datetime.utcnow(),
        errors=errors,
    )
