"""Tolerant structured-output parser.

Free-tier OpenRouter models occasionally emit JSON with stray trailing
characters, unescaped quotes, missing commas, or mismatched brackets that
`with_structured_output` (function-calling under the hood) refuses outright.
The fallback chain doesn't help — every free model has similar quirks.

Strategy (in order, cheapest first):
    1. Strict path: `model.with_structured_output(Schema, method="json_mode")`
       — JSON mode is permissive about exact wire format and works on more
       free models than function-calling does.
    2. Repair path: get the raw text response, run `json-repair` to fix
       common malformations (trailing braces, single quotes, etc.), then
       validate against the Pydantic schema.
    3. Last resort: caller-supplied default.

The cost of (1) is one LLM call. The cost of (2) is one extra LLM call when
(1) fails. We don't retry the model again past that — the fallback model
chain inside `get_*_llm()` already took care of vendor diversity.
"""
from __future__ import annotations

import json
import logging
from typing import Type, TypeVar

import json_repair
from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def parse_with_schema(text: str, schema: Type[T]) -> T | None:
    """Best-effort: strict JSON → repaired JSON → None."""
    if not text:
        return None
    # Strip markdown fences the LLM sometimes adds.
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # ```json\n...\n```
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()

    # First try strict JSON
    try:
        return schema.model_validate(json.loads(cleaned))
    except (json.JSONDecodeError, ValidationError):
        pass

    # Repair pass
    try:
        repaired = json_repair.loads(cleaned)
        if isinstance(repaired, dict):
            return schema.model_validate(repaired)
    except (ValueError, ValidationError) as e:
        log.debug("json-repair pass failed: %s", e)

    return None


def run_structured(
    llm: Runnable,
    prompt: ChatPromptTemplate,
    schema: Type[T],
    inputs: dict,
) -> T | None:
    """Try strict structured output; on failure, fall back to raw + repair.

    Returns None only if BOTH paths fail — the caller decides what to do
    (typically: surface a graceful "I gathered data but couldn't compose"
    message rather than raising).
    """
    # Path 1: strict via json_mode (works on more free models than function_calling)
    try:
        chain = prompt | llm.with_structured_output(schema, method="json_mode")
        return chain.invoke(inputs)
    except Exception as e:
        log.warning("strict json_mode failed for %s: %s", schema.__name__, e)

    # Path 2: raw text + json-repair + Pydantic
    try:
        raw_chain = prompt | llm
        response = raw_chain.invoke(inputs)
        text = response.content if isinstance(response, BaseMessage) else str(response)
        if isinstance(text, list):  # multi-modal response shape
            text = " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in text)
        parsed = parse_with_schema(text, schema)
        if parsed is not None:
            return parsed
        log.warning("repair pass also failed for %s; raw=%r", schema.__name__, str(text)[:200])
    except Exception as e:
        log.exception("raw path failed for %s: %s", schema.__name__, e)

    return None
