"""Centralized config loaded from .env. One import site, no scattered os.getenv calls."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    # LLM
    openrouter_api_key: str
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Market data + macro
    finnhub_api_key: str = ""
    fred_api_key: str = ""

    # Observability
    langchain_api_key: str = ""
    langchain_tracing_v2: bool = False
    langchain_project: str = "finstock-research"

    # App
    log_level: str = "INFO"
    cache_dir: Path = PROJECT_ROOT / ".diskcache"

    # Paths
    data_dir: Path = PROJECT_ROOT / "data"
    knowledge_dir: Path = PROJECT_ROOT / "data" / "knowledge"
    chroma_dir: Path = PROJECT_ROOT / "data" / "chroma_db"
    evals_dir: Path = PROJECT_ROOT / "evals"

    # OpenRouter free-tier model chain.
    #
    # Primary: `openrouter/owl-alpha` — stealth alpha checkpoint, 1M-token
    # context, native tool use and structured-output support, free during
    # the alpha window. Chosen over Nemotron because Nemotron's quality
    # depends on chain-of-thought reasoning, and turning reasoning on pushed
    # synthesis past 4 minutes on free tier (unacceptable UX) while turning
    # it off left a slow non-reasoning model. Owl produces good structured
    # output without needing reasoning_effort > minimal.
    #
    # Resilience: the fallback chain spans three other vendors (DeepSeek,
    # GPT-OSS family, Z-AI). Stealth alphas can be renamed or pulled with
    # little notice, so the system must degrade gracefully when Owl is
    # unavailable — `with_fallbacks` handles the retry order in src/llm.py.
    #
    # Privacy note: OpenRouter logs prompts/completions for stealth alphas.
    # No PII / no proprietary data flows through this system, but the README
    # documents the trade-off for interviewers.
    model_smart: str = "openrouter/owl-alpha"
    model_fast: str = "openai/gpt-oss-20b:free"
    model_fallback_1: str = "deepseek/deepseek-chat-v3.1:free"
    model_fallback_2: str = "z-ai/glm-4.5-air:free"
    model_fallback_3: str = "openai/gpt-oss-120b:free"

    # OpenRouter recommends these headers for analytics on the free tier.
    openrouter_referer: str = "https://github.com/finstock/research-assistant"
    openrouter_app_name: str = "FinStock Research Assistant"


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    s = Settings(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY", ""),
        finnhub_api_key=os.getenv("FINNHUB_API_KEY", ""),
        fred_api_key=os.getenv("FRED_API_KEY", ""),
        langchain_api_key=os.getenv("LANGCHAIN_API_KEY", ""),
        langchain_tracing_v2=_bool("LANGCHAIN_TRACING_V2", False),
        langchain_project=os.getenv("LANGCHAIN_PROJECT", "finstock-research"),
        log_level=os.getenv("FINSTOCK_LOG_LEVEL", "INFO"),
        cache_dir=Path(os.getenv("FINSTOCK_CACHE_DIR", str(PROJECT_ROOT / ".diskcache"))),
    )
    s.cache_dir.mkdir(parents=True, exist_ok=True)
    s.knowledge_dir.mkdir(parents=True, exist_ok=True)
    s.chroma_dir.mkdir(parents=True, exist_ok=True)
    return s


SETTINGS = load_settings()
