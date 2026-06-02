/**
 * Horizontal bar mini-chart for 2-6 comparable values.
 *
 * Pure CSS — no Plotly, no recharts. Bars are absolute-positioned divs
 * sized as a percentage of the max-absolute-value in the set. Negative
 * values (e.g. YTD return -3.4%) render mirrored to the left of a centre
 * axis when any value is negative; otherwise it's a left-anchored bar.
 */
import { motion } from "framer-motion";
import type { Comparison } from "../types";
import type { ReactNode } from "react";

interface ComparisonBarsProps {
  comparison: Comparison;
}

function fmt(value: number, unit: string | null): string {
  // Light formatting: keep 2 decimal places unless the value is large.
  const abs = Math.abs(value);
  const formatted =
    abs >= 1000
      ? value.toLocaleString(undefined, { maximumFractionDigits: 0 })
      : value.toLocaleString(undefined, {
          minimumFractionDigits: abs < 10 ? 2 : 1,
          maximumFractionDigits: 2,
        });
  return unit ? `${formatted}${unit}` : formatted;
}

function citationsIn(text: string): ReactNode {
  const re = /\[(\d+)\]/g;
  const parts: ReactNode[] = [];
  let last = 0;
  let m: RegExpExecArray | null;
  let idx = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    parts.push(
      <a key={idx++} href={`#src-${m[1]}`}>
        <sup className="cite">[{m[1]}]</sup>
      </a>,
    );
    last = re.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts.length === 1 ? parts[0] : <>{parts}</>;
}

export function ComparisonBars({ comparison }: ComparisonBarsProps) {
  const { title, items, note } = comparison;
  if (!items || items.length < 2) return null;

  const maxAbs = Math.max(...items.map((i) => Math.abs(i.value)));
  const hasNegative = items.some((i) => i.value < 0);

  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">{title}</div>
      <div className="space-y-2.5 border-t border-ink/15 pt-3">
        {items.map((it, i) => {
          const widthPct =
            maxAbs > 0 ? (Math.abs(it.value) / maxAbs) * 100 : 0;
          const negative = it.value < 0;
          return (
            <div key={i} className="grid grid-cols-[10rem_1fr_5rem] gap-3 items-center">
              <div className="font-serif text-sm text-ink truncate">{it.label}</div>
              <div className="relative h-5 bg-ink/[0.04]">
                {hasNegative && (
                  <div
                    aria-hidden
                    className="absolute top-0 bottom-0 left-1/2 w-px bg-ink/30"
                  />
                )}
                <div
                  className="absolute top-0 bottom-0 bg-masthead/70"
                  style={
                    hasNegative
                      ? {
                          left: negative ? `${50 - widthPct / 2}%` : "50%",
                          width: `${widthPct / 2}%`,
                        }
                      : { left: 0, width: `${widthPct}%` }
                  }
                />
              </div>
              <div className="font-mono num text-sm text-ink text-right">
                {fmt(it.value, it.unit)}
              </div>
            </div>
          );
        })}
      </div>
      {note && (
        <p className="font-serif italic text-xs text-ink-muted mt-2 max-w-prose">
          {citationsIn(note)}
        </p>
      )}
    </motion.section>
  );
}
