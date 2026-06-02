/**
 * Editorial data table — proper HTML table with hairline borders and
 * right-aligned monospaced numeric cells (detected by a regex on cell text).
 *
 * The LLM populates these via the `tables` field on SynthesisOutput. The
 * sanitizer upstream already drops misaligned rows, so we render whatever
 * arrives without further validation.
 */
import { motion } from "framer-motion";
import type { DataTable as DataTableT } from "../types";
import type { ReactNode } from "react";

interface DataTableProps {
  table: DataTableT;
}

// "Numeric-looking" cells get right-aligned monospace treatment.
// Tolerates currency symbols, %, commas, leading +/-, trailing letters
// (e.g. "1.2B", "₹4.5L Cr").
const NUMERIC_RE = /^[\s+\-]?[\$₹€£¥]?\s*[\d,]+(\.\d+)?\s*[%a-zA-Z₹$]*\s*$/;

function isNumericLike(s: string): boolean {
  return NUMERIC_RE.test((s || "").trim());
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

export function DataTable({ table }: DataTableProps) {
  // Pre-decide alignment per column: numeric if MOST cells in that column
  // are numeric-looking (handles header rows being text-only).
  const numericCols = table.columns.map((_, ci) => {
    const cells = table.rows.map((r) => r[ci]).filter(Boolean);
    if (cells.length === 0) return false;
    const numeric = cells.filter(isNumericLike).length;
    return numeric / cells.length >= 0.5;
  });

  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">{table.title}</div>
      <div className="overflow-x-auto border-t border-b border-ink/15">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-ink/10">
              {table.columns.map((c, i) => (
                <th
                  key={i}
                  className={
                    "label py-2 px-3 " +
                    (numericCols[i] ? "text-right" : "text-left")
                  }
                >
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, ri) => (
              <tr
                key={ri}
                className="border-b border-ink/5 last:border-b-0 hover:bg-ink/[0.02]"
              >
                {row.map((cell, ci) => (
                  <td
                    key={ci}
                    className={
                      "py-2 px-3 " +
                      (numericCols[ci]
                        ? "font-mono num text-right text-ink"
                        : "font-serif text-ink-soft")
                    }
                  >
                    {citationsIn(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.note && (
        <p className="font-serif italic text-xs text-ink-muted mt-2 max-w-prose">
          {citationsIn(table.note)}
        </p>
      )}
    </motion.section>
  );
}
