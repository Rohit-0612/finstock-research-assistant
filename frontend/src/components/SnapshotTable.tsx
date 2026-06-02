/**
 * Editorial market snapshot. Reads as a printed price box, not a "dashboard
 * card". The headline number is large and tabular. Supporting figures appear
 * in a compact key/value strip below.
 */
import { motion } from "framer-motion";
import type { MarketSnapshot } from "../types";
import { fmtCompact, fmtCurrency, fmtInt, fmtNumber, fmtPct } from "../lib/format";

interface SnapshotTableProps {
  snapshots: MarketSnapshot[];
}

export function SnapshotTable({ snapshots }: SnapshotTableProps) {
  if (snapshots.length === 0) return null;
  return (
    <section>
      <div className="label mb-3">Snapshot</div>
      <div className="space-y-6">
        {snapshots.map((s, i) => (
          <SnapshotRow key={i} s={s} />
        ))}
      </div>
    </section>
  );
}

function SnapshotRow({ s }: { s: MarketSnapshot }) {
  const up = (s.change ?? 0) >= 0;
  const deltaColor = up ? "text-gain" : "text-loss";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4 }}
      className="space-y-3"
    >
      {/* Headline: ticker + price + delta */}
      <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
        <div>
          <span className="font-serif text-2xl font-semibold tracking-tight">
            {s.ticker.symbol}
          </span>
          <span className="ml-2 label">{s.ticker.exchange}</span>
        </div>
        <div className="ml-auto flex items-baseline gap-3">
          <span className="font-mono text-3xl font-medium num tracking-tight">
            {fmtCurrency(s.price, s.currency)}
          </span>
          <span className={`font-mono num text-sm ${deltaColor}`}>
            {s.change !== null ? (up ? "+" : "") + fmtNumber(s.change) : "—"}
          </span>
          <span className={`font-mono num text-sm ${deltaColor}`}>{fmtPct(s.change_pct)}</span>
        </div>
      </div>

      {/* Hairline */}
      <div className="hr-hairline" />

      {/* Tabular key/value strip */}
      <dl className="grid grid-cols-2 sm:grid-cols-3 gap-x-8 gap-y-2 text-sm">
        <Item label="Prev close" value={fmtCurrency(s.prev_close, s.currency)} />
        <Item label="Day range" value={`${fmtNumber(s.day_low)} – ${fmtNumber(s.day_high)}`} />
        <Item
          label="52-week range"
          value={`${fmtNumber(s.week_52_low)} – ${fmtNumber(s.week_52_high)}`}
        />
        <Item label="Volume" value={fmtCompact(s.volume)} />
        <Item label="Avg vol (3m)" value={fmtCompact(s.avg_volume)} />
        <Item label="Market cap" value={fmtCompact(s.market_cap)} />
        <Item label="P/E (TTM)" value={fmtNumber(s.pe_ratio)} />
        <Item label="RSI (14)" value={fmtNumber(s.indicators?.rsi_14)} />
        <Item label="50-day SMA" value={fmtNumber(s.indicators?.sma_50)} />
        <Item label="200-day SMA" value={fmtNumber(s.indicators?.sma_200)} />
        <Item
          label="Bollinger (20,2)"
          value={
            s.indicators?.bb_lower !== null && s.indicators?.bb_upper !== null
              ? `${fmtNumber(s.indicators?.bb_lower)} – ${fmtNumber(s.indicators?.bb_upper)}`
              : "—"
          }
        />
        <Item
          label="MACD (12,26,9)"
          value={
            s.indicators?.macd !== null
              ? `${fmtNumber(s.indicators?.macd)} / ${fmtNumber(s.indicators?.macd_signal)}`
              : "—"
          }
        />
      </dl>

      {s.errors.length > 0 && (
        <div className="text-xs italic text-ink-muted">
          Notes: {s.errors.join("; ")}
        </div>
      )}

      <div className="label">
        Source: {s.source} · as of {new Date(s.as_of).toLocaleString("en-GB")}
        {s.volume !== null && <span className="ml-2">(volume {fmtInt(s.volume)})</span>}
      </div>
    </motion.div>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between border-b border-ink/8 pb-1">
      <dt className="text-ink-muted font-sans text-[0.78rem] uppercase tracking-[0.08em]">
        {label}
      </dt>
      <dd className="font-mono num text-ink">{value}</dd>
    </div>
  );
}
