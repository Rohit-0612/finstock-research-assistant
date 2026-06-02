"""Eval runner.

Usage:
    python -m evals.runner --schema-only      # validate JSON only (no API calls)
    python -m evals.runner --guardrail-only   # run Node 1 against all queries
    python -m evals.runner --full             # full pipeline (Phase 3+)

Designed to run *before* the rest of the system is built so we can score
routing accuracy from Day 1 — per spec ("Build evaluation harness on Day 1
before adding more features").
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from evals.scorers import aggregate, score_routing, score_synthesis

QUERIES_PATH = Path(__file__).parent / "test_queries.json"
console = Console()


def load_queries() -> list[dict]:
    with QUERIES_PATH.open() as f:
        data = json.load(f)
    return data["queries"]


def cmd_schema_only(queries: list[dict]) -> int:
    """Validate every test case parses against our Pydantic schemas."""
    from src.schemas import AgentName, GuardrailDecision, Intent, Ticker

    failures = 0
    for q in queries:
        try:
            exp = q["expected"]
            GuardrailDecision(
                is_safe=exp["is_safe"],
                intent=Intent(exp["intent"]),
                tickers=[Ticker(**t) for t in exp.get("tickers", [])],
                agents_needed=[AgentName(a) for a in exp.get("agents_needed", [])],
                reason="schema-validation",
            )
        except Exception as e:
            failures += 1
            console.print(f"[red]FAIL[/red] {q['id']}: {e}")
    total = len(queries)
    console.print(f"\n[bold]Schema validation:[/bold] {total - failures}/{total} ok")
    return 0 if failures == 0 else 1


def cmd_guardrail_only(queries: list[dict]) -> int:
    """Run only Node 1 (guardrail+analyzer) and score routing."""
    try:
        from src.agents.guardrail import analyze_query  # lazy import — Phase 3
    except ImportError:
        console.print(
            "[yellow]guardrail node not implemented yet[/yellow] "
            "(Phase 3 — re-run after src/agents/guardrail.py exists)"
        )
        return 0

    rows = []
    table = Table(title="Guardrail / Routing scores")
    table.add_column("ID")
    table.add_column("Category")
    table.add_column("Safe?", justify="center")
    table.add_column("Intent", justify="center")
    table.add_column("Tickers", justify="center")
    table.add_column("Agents", justify="center")

    for q in queries:
        decision = analyze_query(q["query"])
        scores = score_routing(decision, q["expected"])
        rows.append(scores)

        def mark(b: bool) -> str:
            return "[green]ok[/green]" if b else "[red]x[/red]"

        table.add_row(
            q["id"],
            q["category"],
            mark(scores["is_safe_correct"]),
            mark(scores["intent_correct"]),
            mark(scores["tickers_correct"]),
            mark(scores["agents_correct"]),
        )

    console.print(table)
    agg = aggregate(rows)
    console.print("\n[bold]Pass rates:[/bold]")
    for k, v in agg.items():
        console.print(f"  {k}: {v:.1%}")
    return 0


def cmd_full(queries: list[dict]) -> int:
    """Full end-to-end pipeline. Requires graph + all specialists wired."""
    try:
        from src.graph.build import build_graph  # Phase 3
    except ImportError:
        console.print(
            "[yellow]full graph not implemented yet[/yellow] "
            "(Phase 3 — re-run after src/graph/build.py exists)"
        )
        return 0

    graph = build_graph()
    routing_rows, synth_rows = [], []

    for q in queries:
        state = graph.invoke({"query": q["query"], "thread_id": f"eval-{q['id']}"})
        if state.get("guardrail"):
            routing_rows.append(score_routing(state["guardrail"], q["expected"]))
        if state.get("synthesis"):
            synth_rows.append(score_synthesis(state["synthesis"], q["expected"]["is_safe"]))

    console.print("\n[bold]Routing pass rates:[/bold]")
    for k, v in aggregate(routing_rows).items():
        console.print(f"  {k}: {v:.1%}")
    console.print("\n[bold]Synthesis pass rates:[/bold]")
    for k, v in aggregate(synth_rows).items():
        console.print(f"  {k}: {v:.1%}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="evals.runner")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--schema-only", action="store_true")
    group.add_argument("--guardrail-only", action="store_true")
    group.add_argument("--full", action="store_true")
    args = p.parse_args()

    queries = load_queries()
    console.print(f"[dim]Loaded {len(queries)} labeled queries from {QUERIES_PATH.name}[/dim]\n")

    if args.schema_only:
        return cmd_schema_only(queries)
    if args.guardrail_only:
        return cmd_guardrail_only(queries)
    return cmd_full(queries)


if __name__ == "__main__":
    sys.exit(main())
