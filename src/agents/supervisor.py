"""Node 2: supervisor.

Pure routing. No LLM — the routing plan is already in `state["guardrail"]`,
produced by Node 1. The supervisor's job is to expose the fanout decision
as a list of specialist node names for LangGraph's conditional edge.

Why a no-op node instead of routing directly from guardrail's conditional
edge: keeping the supervisor as a real graph node makes the topology match
the spec one-to-one (5 nodes), and it produces clean LangSmith traces with
a visible 'supervisor' step that names the agents being fanned out.
"""
from __future__ import annotations

import logging

from src.schemas import GraphState

log = logging.getLogger(__name__)


def node_supervisor(state: GraphState) -> dict:
    """No-op node — routing happens in the conditional edge below."""
    decision = state.get("guardrail")
    if decision is None:
        log.warning("supervisor invoked with no guardrail decision")
        return {}
    log.debug("supervisor fanout: %s", [a.value for a in decision.agents_needed])
    return {}


def fanout(state: GraphState) -> list[str]:
    """Return the list of specialist node names to fire in parallel.

    LangGraph treats a list-returning conditional-edge function as parallel
    fanout. If empty (shouldn't happen on safe queries; the after-guardrail
    edge already redirects dangerous ones to synthesis), we fall through to
    synthesis so the graph never deadlocks.
    """
    decision = state.get("guardrail")
    if decision is None or not decision.agents_needed:
        return ["synthesis"]
    return [a.value for a in decision.agents_needed]
