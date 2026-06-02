/**
 * One research brief. Editorial composition:
 *
 *   [ question as title ]
 *   asked · ticker badges
 *   ════════════════════════════════════ (hairline)
 *
 *   NOTES          (the prose — primary content)
 *   SOURCES        (numbered)
 *   SNAPSHOT       (market data, only if present)
 *   NEWS           (only if present)
 *
 *   <footer: disclaimer · confidence · data as of>
 */
import { motion } from "framer-motion";
import type { BriefRecord } from "../types";
import { fmtDate } from "../lib/format";
import { Notes } from "./Notes";
import { Sources } from "./Sources";
import { SnapshotTable } from "./SnapshotTable";
import { NewsRail } from "./NewsRail";
import { RefusalNote } from "./RefusalNote";
import { ErrorNote } from "./ErrorNote";
import { AgentTrace } from "./AgentTrace";
import { ChartPanel } from "./PriceChart";
import { KeyTakeaways } from "./KeyTakeaways";
import { AtAGlance } from "./AtAGlance";
import { DataTable } from "./DataTable";
import { ComparisonBars } from "./ComparisonBars";
import { Caveats } from "./Caveats";

interface BriefProps {
  brief: BriefRecord;
  pending?: boolean;
}

export function Brief({ brief, pending }: BriefProps) {
  const { state, query, askedAt, stages = [], error } = brief;
  const tickers = state.guardrail?.tickers ?? [];
  const errored = !!error;
  const refused = !errored && (state.synthesis?.blocked || state.guardrail?.is_safe === false);
  const refusalReason =
    state.synthesis?.block_reason || state.guardrail?.reason ||
    state.synthesis?.answer ||
    "This question falls outside what a research tool should answer.";

  return (
    <motion.article
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, ease: "easeOut" }}
      className="space-y-7"
    >
      {/* Headline */}
      <header>
        <h2 className="font-serif text-[1.9rem] leading-[1.18] tracking-tight text-ink">
          {query}
        </h2>
        <div className="mt-2 flex flex-wrap items-center gap-3 label">
          <span>Asked {fmtDate(askedAt)}</span>
          {tickers.length > 0 && (
            <span className="flex items-center gap-2">
              <span className="text-ink-faint">·</span>
              {tickers.map((t, i) => (
                <span key={i} className="font-mono num text-ink-soft normal-case tracking-normal">
                  {t.symbol}
                  <span className="text-ink-faint">/{t.exchange}</span>
                </span>
              ))}
            </span>
          )}
        </div>
        <div className="hr-hairline mt-5" />
      </header>

      {/* Pending state — agent trace */}
      {pending && (
        <div className="py-2">
          <div className="label mb-3">In progress</div>
          <AgentTrace stages={stages} />
        </div>
      )}

      {/* Error path — distinct from refusal because the system didn't answer */}
      {!pending && errored && error && (
        <ErrorNote kind={error.kind} message={error.message} />
      )}

      {/* Refusal path — short, editorial */}
      {!pending && !errored && refused && <RefusalNote reason={refusalReason} />}

      {/* Normal path — chunked editorial layout. Order:
            Takeaways (lede) → At a glance (stat grid) → Notes (prose) →
            Tables → Comparisons → Caveats → Market snapshot →
            Charts → News → Sources (collapsible) */}
      {!pending && !errored && !refused && state.synthesis && (
        <>
          <KeyTakeaways items={state.synthesis.key_takeaways ?? []} />
          <AtAGlance items={state.synthesis.at_a_glance ?? []} />
          <Notes body={state.synthesis.answer} />
          {(state.synthesis.tables ?? []).map((t, i) => (
            <DataTable key={`tbl-${i}`} table={t} />
          ))}
          {(state.synthesis.comparisons ?? []).map((c, i) => (
            <ComparisonBars key={`cmp-${i}`} comparison={c} />
          ))}
          <Caveats items={state.synthesis.caveats ?? []} />
          {state.market && state.market.length > 0 && <SnapshotTable snapshots={state.market} />}
          {state.market?.flatMap((m) => m.charts ?? []).length ? (
            <ChartPanel charts={state.market.flatMap((m) => m.charts ?? [])} />
          ) : null}
          <NewsRail news={state.news} />
          <Sources citations={state.synthesis.citations} />
        </>
      )}

      {/* Footer — small, single line, italic. Suppressed on error path. */}
      {!pending && !errored && state.synthesis && (
        <footer className="pt-4 border-t border-ink/8">
          <div className="flex flex-wrap items-baseline justify-between gap-3 label">
            <span>{state.synthesis.disclaimer}</span>
            <span className="flex gap-3 items-baseline">
              {state.synthesis.confidence && (
                <span>Confidence · {state.synthesis.confidence}</span>
              )}
              <span>Data as of {fmtDate(state.synthesis.data_as_of)}</span>
            </span>
          </div>
          {stages.length > 0 && (
            <div className="mt-2">
              <AgentTrace stages={stages} collapsed />
            </div>
          )}
        </footer>
      )}
    </motion.article>
  );
}
