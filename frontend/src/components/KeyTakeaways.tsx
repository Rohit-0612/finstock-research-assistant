/**
 * Lede block — the first thing a reader sees after the headline.
 *
 * Renders 3-5 bullets in larger serif, with a thin ink-red rule and a
 * subtle "Takeaways" eyebrow. Inline [n] markers become clickable
 * superscripts that scroll to the matching Sources entry.
 */
import { motion } from "framer-motion";
import type { ReactNode } from "react";

interface KeyTakeawaysProps {
  items: string[];
}

function withCitations(text: string, keyPrefix: string): ReactNode {
  const parts: ReactNode[] = [];
  const re = /\[(\d+)\]/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let idx = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    const n = m[1];
    parts.push(
      <a key={`${keyPrefix}-c-${idx++}`} href={`#src-${n}`}>
        <sup className="cite">[{n}]</sup>
      </a>,
    );
    last = re.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return <>{parts}</>;
}

export function KeyTakeaways({ items }: KeyTakeawaysProps) {
  if (!items || items.length === 0) return null;
  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">Takeaways</div>
      <ul className="space-y-2.5 max-w-prose">
        {items.map((b, i) => (
          <li key={i} className="flex gap-3 items-baseline">
            <span
              aria-hidden
              className="font-mono num text-masthead shrink-0 leading-none"
              style={{ fontSize: "0.9rem" }}
            >
              {String(i + 1).padStart(2, "0")}
            </span>
            <span className="font-serif text-[1.08rem] leading-[1.55] text-ink">
              {withCitations(b, `tk-${i}`)}
            </span>
          </li>
        ))}
      </ul>
    </motion.section>
  );
}
