/**
 * Compact stat grid — pulled out of the prose so key numbers are scannable.
 *
 * Layout: responsive 2-column on small screens, 3-column from md up.
 * Each cell: small uppercase label, big monospace value, optional sub line.
 */
import { motion } from "framer-motion";
import type { KeyValue } from "../types";

interface AtAGlanceProps {
  items: KeyValue[];
}

export function AtAGlance({ items }: AtAGlanceProps) {
  if (!items || items.length === 0) return null;
  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">At a glance</div>
      <div className="grid grid-cols-2 md:grid-cols-3 gap-x-6 gap-y-4 border-t border-ink/15 pt-4">
        {items.map((cell, i) => (
          <div key={i} className="flex flex-col gap-0.5">
            <span className="label text-ink-muted">{cell.label}</span>
            <span className="font-mono num text-ink text-lg leading-tight">
              {cell.value}
            </span>
            {cell.sub && (
              <span className="font-serif italic text-xs text-ink-muted">
                {cell.sub}
              </span>
            )}
          </div>
        ))}
      </div>
    </motion.section>
  );
}
