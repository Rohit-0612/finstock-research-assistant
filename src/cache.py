"""Disk-backed TTL cache.

Why diskcache (and not Redis / functools.lru_cache):
    * No server process — runs on a free-tier MacBook Air with zero ops.
    * Persists across restarts (price snapshots survive a `streamlit rerun`).
    * Thread- and process-safe (Streamlit reruns + LangGraph parallel fanout
      can hit the same key concurrently).

Usage::

    @cached(ttl=300, namespace="yfinance")
    def fetch_price(symbol: str) -> dict: ...
"""
from __future__ import annotations

import functools
import hashlib
import json
from typing import Any, Callable

import diskcache as dc

from .config import SETTINGS

_cache: dc.Cache | None = None


def _get() -> dc.Cache:
    global _cache
    if _cache is None:
        _cache = dc.Cache(str(SETTINGS.cache_dir))
    return _cache


def _key(namespace: str, args: tuple, kwargs: dict) -> str:
    payload = json.dumps([args, sorted(kwargs.items())], default=str, sort_keys=True)
    digest = hashlib.sha1(payload.encode()).hexdigest()[:16]
    return f"{namespace}:{digest}"


def cached(ttl: int, namespace: str) -> Callable:
    """TTL-cache decorator. ttl in seconds.

    Cache misses run the function; hits return the persisted value. Errors are
    NOT cached — a failed yfinance call won't poison the next 5 minutes.
    """

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            cache = _get()
            key = _key(namespace, args, kwargs)
            hit = cache.get(key, default=None)
            if hit is not None:
                return hit
            result = fn(*args, **kwargs)
            if result is not None:
                cache.set(key, result, expire=ttl)
            return result

        return wrapper

    return decorator


def clear_namespace(namespace: str) -> int:
    """Drop all entries with a given namespace prefix. Returns count removed."""
    cache = _get()
    keys = [k for k in cache.iterkeys() if isinstance(k, str) and k.startswith(f"{namespace}:")]
    for k in keys:
        del cache[k]
    return len(keys)
