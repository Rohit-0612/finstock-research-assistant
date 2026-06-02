/**
 * App shell. Owns the conversation state (briefs + the in-flight brief),
 * drives the SSE stream, and lays out the editorial column.
 *
 * Layout:
 *   [ Masthead ]
 *   ── ink-red rule ──
 *   [ EmptyState ] (until first brief)
 *   [ Brief 1 ]
 *   [ Brief 2 ]
 *   …
 *   [ Composer (sticky bottom of column, not the viewport — preserves
 *               the editorial feel) ]
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { AnimatePresence } from "framer-motion";
import { Masthead } from "./components/Masthead";
import { Composer } from "./components/Composer";
import { Brief } from "./components/Brief";
import { EmptyState } from "./components/EmptyState";
import { streamQuery } from "./api";
import type { BriefRecord, FinalState, PipelineNode, StageProgress } from "./types";
import { randomId } from "./lib/format";

const THREAD_KEY = "finstock.threadId";

export default function App() {
  const [briefs, setBriefs] = useState<BriefRecord[]>([]);
  const [pending, setPending] = useState<BriefRecord | null>(null);
  const [threadId, setThreadId] = useState<string>("");
  const composerRef = useRef<HTMLDivElement>(null);
  const tailRef = useRef<HTMLDivElement>(null);

  // Initialise thread id once; persist across reloads so the LangGraph
  // MemorySaver keeps multi-turn context within the same session.
  useEffect(() => {
    let id = localStorage.getItem(THREAD_KEY);
    if (!id) {
      id = `thr_${randomId()}`;
      localStorage.setItem(THREAD_KEY, id);
    }
    setThreadId(id);
  }, []);

  // Smooth-scroll new content into view as it lands.
  useEffect(() => {
    tailRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [briefs.length, pending?.stages?.length]);

  const submit = useCallback(
    async (query: string) => {
      if (!query.trim() || !threadId) return;
      const id = randomId();
      const stages: StageProgress[] = [];
      setPending({
        id,
        query,
        askedAt: Date.now(),
        state: {},
        stages,
      });

      try {
        for await (const ev of streamQuery(query, threadId)) {
          if (ev.event === "stage") {
            const node = ev.data.node as PipelineNode;
            const status = ev.data.status as "running" | "done";
            stages.push({ node, status, startedAt: Date.now(), endedAt: status === "done" ? Date.now() : undefined });
            // Mutate previous "running" of same node into "done" when we see the matching done event.
            if (status === "done") {
              for (let i = stages.length - 2; i >= 0; i--) {
                if (stages[i].node === node && stages[i].status === "running") {
                  stages[i].status = "done";
                  stages[i].endedAt = Date.now();
                  stages.splice(stages.length - 1, 1); // drop the duplicate "done" we just pushed
                  break;
                }
              }
            }
            setPending((p) => (p ? { ...p, stages: [...stages] } : p));
          } else if (ev.event === "complete") {
            const state: FinalState = ev.data.state ?? {};
            setBriefs((bs) => [
              ...bs,
              {
                id,
                query,
                askedAt: Date.now(),
                state,
                stages: [...stages],
              },
            ]);
            setPending(null);
          } else if (ev.event === "error") {
            console.error("stream error", ev.data);
            setBriefs((bs) => [
              ...bs,
              {
                id,
                query,
                askedAt: Date.now(),
                state: {},
                stages: [...stages],
                error: { kind: "server", message: ev.data.message ?? "unknown server error" },
              },
            ]);
            setPending(null);
          }
        }
      } catch (err) {
        console.error(err);
        setBriefs((bs) => [
          ...bs,
          {
            id,
            query,
            askedAt: Date.now(),
            state: {},
            stages: [...stages],
            error: {
              kind: "network",
              message: err instanceof Error ? err.message : "could not reach the research server",
            },
          },
        ]);
        setPending(null);
      }
    },
    [threadId],
  );

  return (
    <div className="min-h-screen paper-grain">
      <Masthead threadId={threadId || "loading"} />

      <main className="mx-auto max-w-brief px-6 pt-10 pb-32">
        {briefs.length === 0 && !pending && <EmptyState onPick={submit} />}

        <div className="space-y-16">
          <AnimatePresence initial={false}>
            {briefs.map((b) => (
              <Brief key={b.id} brief={b} />
            ))}
          </AnimatePresence>

          {pending && <Brief brief={pending} pending />}
        </div>

        <div ref={tailRef} />

        <div ref={composerRef} className="mt-16 pt-8 border-t border-ink/15">
          <Composer onSubmit={submit} disabled={!!pending} />
        </div>
      </main>
    </div>
  );
}
