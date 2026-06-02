/**
 * Vertical agent timeline shown while a brief is being assembled.
 * Each stage row reveals its check-mark via an SVG stroke animation when
 * `status === "done"`. After completion the trace collapses to a single
 * tight strip: "via guardrail · market · news · synthesis · 2.3s".
 */
import { motion } from "framer-motion";
import { useMemo } from "react";
import type { PipelineNode, StageProgress } from "../types";

const LABELS: Record<PipelineNode, string> = {
  guardrail: "Reviewed query",
  supervisor: "Routed agents",
  market: "Fetched market data",
  news: "Gathered recent news",
  rag: "Consulted knowledge base",
  synthesis: "Composed brief",
};

interface AgentTraceProps {
  stages: StageProgress[];
  collapsed?: boolean;
}

export function AgentTrace({ stages, collapsed }: AgentTraceProps) {
  if (stages.length === 0) return null;

  const totalMs = useMemo(() => {
    const start = stages[0]?.startedAt ?? 0;
    const end = stages.at(-1)?.endedAt ?? Date.now();
    return Math.max(0, end - start);
  }, [stages]);

  if (collapsed) {
    const visible = stages
      .filter((s) => s.status === "done" && s.node !== "supervisor")
      .map((s) => s.node);
    return (
      <div className="label flex items-center gap-1.5 flex-wrap">
        <span>Worked</span>
        {visible.map((n, i) => (
          <span key={i} className="lowercase tracking-normal text-ink-muted">
            {LABELS[n].toLowerCase()}
            {i < visible.length - 1 ? <span className="mx-1 text-ink-faint">·</span> : null}
          </span>
        ))}
        <span className="ml-1 tabular-nums">· {(totalMs / 1000).toFixed(1)}s</span>
      </div>
    );
  }

  return (
    <ol className="space-y-2.5">
      {stages.map((s, i) => (
        <li key={`${s.node}-${i}`} className="flex items-center gap-3">
          <StageMark status={s.status} />
          <span
            className={
              "font-sans text-[0.92rem] " +
              (s.status === "done" ? "text-ink-soft" : "text-ink")
            }
          >
            {LABELS[s.node] ?? s.node}
            {s.status === "running" && <DotEllipsis />}
          </span>
        </li>
      ))}
    </ol>
  );
}

function StageMark({ status }: { status: "running" | "done" }) {
  if (status === "done") {
    return (
      <svg width="14" height="14" viewBox="0 0 14 14" className="shrink-0">
        <motion.path
          d="M2 7.5 L6 11 L12 3"
          fill="none"
          stroke="#962d22"
          strokeWidth="1.6"
          strokeLinecap="square"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 0.35, ease: "easeOut" }}
        />
      </svg>
    );
  }
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" className="shrink-0">
      <motion.circle
        cx="7"
        cy="7"
        r="3.2"
        fill="none"
        stroke="#101113"
        strokeWidth="1.4"
        strokeDasharray="3.5 4"
        initial={{ rotate: 0 }}
        animate={{ rotate: 360 }}
        transition={{ repeat: Infinity, duration: 1.4, ease: "linear" }}
        style={{ transformOrigin: "7px 7px" }}
      />
    </svg>
  );
}

function DotEllipsis() {
  return (
    <span className="inline-flex gap-0.5 ml-2 align-middle">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="inline-block w-1 h-1 rounded-full bg-ink-muted"
          animate={{ opacity: [0.2, 1, 0.2] }}
          transition={{ duration: 1.2, repeat: Infinity, delay: i * 0.15 }}
        />
      ))}
    </span>
  );
}
