"""FastAPI server that streams FinStock research briefs via SSE.

Run:
    uvicorn backend.server:app --reload --port 8000

API surface:
    POST /api/query            (SSE)  — stream a single research brief
    POST /api/threads          (JSON) — create a new thread id
    GET  /api/health           (JSON)

The streaming endpoint emits four event types the frontend understands:

    event: stage
    data:  {node, status: 'running'|'done', payload?}

    event: token            (reserved; currently unused because the LLM streams
                             structured-output tool-call args, not free tokens)

    event: complete
    data:  {synthesis, market, news, rag, guardrail}

    event: error
    data:  {message}
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from src.config import SETTINGS
from src.schemas import GraphState

# Public node names whose lifecycle we expose to the UI. Order = display order.
_PIPELINE_NODES = ("guardrail", "supervisor", "market", "news", "rag", "synthesis")

logging.basicConfig(level=SETTINGS.log_level)
log = logging.getLogger("finstock.server")

app = FastAPI(title="FinStock Research API", version="1.0.0")

# Permissive CORS in dev. Production deploy would lock this down.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------
class QueryRequest(BaseModel):
    query: str
    thread_id: str | None = None


class NewThreadResponse(BaseModel):
    thread_id: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "llm_configured": bool(SETTINGS.openrouter_api_key),
        "langsmith": SETTINGS.langchain_tracing_v2 and bool(SETTINGS.langchain_api_key),
    }


@app.post("/api/threads", response_model=NewThreadResponse)
def new_thread() -> NewThreadResponse:
    return NewThreadResponse(thread_id=f"thr_{uuid.uuid4().hex[:12]}")


@app.post("/api/query")
async def query(req: QueryRequest):
    """SSE endpoint — streams agent-pipeline events for one research turn."""
    thread_id = req.thread_id or f"thr_{uuid.uuid4().hex[:12]}"
    return EventSourceResponse(_stream(req.query, thread_id))


# ---------------------------------------------------------------------------
# Streaming impl
# ---------------------------------------------------------------------------
def _jsonable(obj):
    """Pydantic v2-friendly serializer."""
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [_jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    return obj


def _send(event: str, payload: dict) -> dict:
    return {"event": event, "data": json.dumps(payload, default=str)}


async def _stream(query_text: str, thread_id: str) -> AsyncGenerator[dict, None]:
    # Lazy import — keeps `uvicorn` startup snappy and avoids eager-loading the
    # embedding model when the user only hits /api/health.
    from src.graph.build import build_graph

    graph = build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    inputs: GraphState = {"query": query_text, "thread_id": thread_id}

    final_state: dict = {}

    try:
        # astream_events gives us per-node start/end signals plus inputs/outputs.
        async for event in graph.astream_events(inputs, config=config, version="v2"):
            kind = event.get("event")
            name = event.get("name")
            if name not in _PIPELINE_NODES:
                continue

            if kind == "on_chain_start":
                yield _send("stage", {"node": name, "status": "running"})

            elif kind == "on_chain_end":
                output = event.get("data", {}).get("output") or {}
                payload = {"node": name, "status": "done", "payload": _jsonable(output)}
                yield _send("stage", payload)
                # Accumulate so we can emit a clean `complete` at the end.
                if isinstance(output, dict):
                    final_state.update(output)

            await asyncio.sleep(0)  # cooperative yield

    except Exception as e:
        log.exception("graph stream failed: %s", e)
        yield _send("error", {"message": f"{e.__class__.__name__}: {e}"})
        return

    yield _send("complete", {"thread_id": thread_id, "state": _jsonable(final_state)})
