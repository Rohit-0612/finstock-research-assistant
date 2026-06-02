/**
 * "What we don't know" — short bullet list under a thin gray rule, italic.
 *
 * The synthesis LLM populates these via `caveats`. Renders only when at
 * least one bullet exists; on refusal/error paths the array is empty.
 */
import { motion } from "framer-motion";
import type { ReactNode } from "react";

interface CaveatsProps {
  items: string[];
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

export function Caveats({ items }: CaveatsProps) {
  if (!items || items.length === 0) return null;
  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">What we don't know</div>
      <ul className="space-y-1.5 max-w-prose border-t border-ink/15 pt-3">
        {items.map((b, i) => (
          <li key={i} className="flex gap-2 items-baseline">
            <span aria-hidden className="text-ink-faint select-none shrink-0">
              ·
            </span>
            <span className="font-serif italic text-[0.98rem] leading-[1.6] text-ink-muted">
              {citationsIn(b)}
            </span>
          </li>
        ))}
      </ul>
    </motion.section>
  );
}
