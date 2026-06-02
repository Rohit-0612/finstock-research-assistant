"""LLM factory.

Two roles:
    * `get_fast_llm()` — small, fast, cheap. Used in the guardrail+analyzer node
      where the structured task is simple and latency dominates UX.
    * `get_smart_llm()` — capable model for synthesis and any node that needs
      strong reasoning. Chained with `with_fallbacks` across three vendors so
      a single provider outage / rate-limit doesn't take the system down.

Both return a `BaseChatModel` (with fallback chain) configured to hit
OpenRouter's OpenAI-compatible API. Callers typically do::

    llm = get_smart_llm()
    chain = prompt | llm.with_structured_output(MySchema)
"""
from __future__ import annotations

from functools import lru_cache

from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI

from .config import SETTINGS


def _make_chat(
    model: str,
    *,
    temperature: float = 0.1,
    max_tokens: int | None = None,
    timeout: int = 45,
    reasoning: str = "minimal",
) -> ChatOpenAI:
    """Build a single ChatOpenAI instance pointed at OpenRouter.

    Default 45s timeout — free-tier models occasionally hang on large contexts;
    we'd rather fall through to a fallback than wait indefinitely.

    Reasoning models (Nvidia Nemotron, GPT-OSS) emit chain-of-thought before
    the final answer. OpenRouter returns this in a separate `reasoning` field
    so it never pollutes our JSON parser, but it still consumes the
    completion-token budget. Owl Alpha is *not* a reasoning model — it
    produces strong structured output directly, so we keep this knob at
    "minimal" for it and only bump it on reasoning-family fallbacks.

    `reasoning` knob:
      * "minimal" — fast, just emits the answer. Right for routing / guardrail
                    AND for Owl Alpha synthesis (it doesn't need CoT).
      * "low"     — modest think-time. Right for reasoning-family fallbacks
                    (Nemotron, gpt-oss) when synthesis needs theme-clustering.
      * "medium"/"high" — heavy reasoning, slow. Not used by default.
    Models that don't support the parameter silently ignore it.
    """
    if not SETTINGS.openrouter_api_key:
        raise RuntimeError(
            "OPENROUTER_API_KEY is empty. Add it to .env to enable LLM calls. "
            "Get a free key at https://openrouter.ai/keys"
        )
    return ChatOpenAI(
        model=model,
        api_key=SETTINGS.openrouter_api_key,
        base_url=SETTINGS.openrouter_base_url,
        temperature=temperature,
        max_tokens=max_tokens,
        default_headers={
            # OpenRouter uses these for analytics and free-tier prioritization.
            "HTTP-Referer": SETTINGS.openrouter_referer,
            "X-Title": SETTINGS.openrouter_app_name,
        },
        extra_body={"reasoning_effort": reasoning},
        timeout=timeout,
        max_retries=1,  # fallback chain handles retry semantics; keep this tight
    )


@lru_cache(maxsize=1)
def get_fast_llm() -> Runnable:
    """Fast-path model for the guardrail+analyzer node.

    Falls back to the smart chain if the fast model is unavailable —
    correctness beats latency.
    """
    # 2000 max_tokens because gpt-oss-20b is a reasoning model and burns
    # completion-token budget on internal chain-of-thought before the answer.
    primary = _make_chat(SETTINGS.model_fast, temperature=0.0, max_tokens=2000)
    fb1 = _make_chat(SETTINGS.model_smart, temperature=0.0, max_tokens=2000)
    fb2 = _make_chat(SETTINGS.model_fallback_1, temperature=0.0, max_tokens=2000)
    return primary.with_fallbacks([fb1, fb2])


@lru_cache(maxsize=1)
def get_smart_llm() -> Runnable:
    """Smart chain for synthesis and any reasoning-heavy step.

    Order is capability first, vendor diversity second:
      Owl Alpha (stealth) -> DeepSeek -> Z-AI GLM-4.5-Air -> GPT-OSS 120B
    Each is a distinct provider so a single-vendor outage degrades, not
    kills, the system. Reasoning is bumped to "low" on the reasoning-family
    fallbacks because their structured-output quality benefits from
    chain-of-thought; it stays "minimal" on Owl Alpha (not a CoT model).
    """
    primary = _make_chat(SETTINGS.model_smart, temperature=0.3, max_tokens=3000, timeout=90, reasoning="minimal")
    fb1 = _make_chat(SETTINGS.model_fallback_1, temperature=0.3, max_tokens=3000, timeout=90, reasoning="low")
    fb2 = _make_chat(SETTINGS.model_fallback_2, temperature=0.3, max_tokens=3000, timeout=90, reasoning="minimal")
    fb3 = _make_chat(SETTINGS.model_fallback_3, temperature=0.3, max_tokens=3000, timeout=90, reasoning="low")
    return primary.with_fallbacks([fb1, fb2, fb3])
