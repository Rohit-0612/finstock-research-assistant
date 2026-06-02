/**
 * Refusal rendering — kept editorial. We do NOT use big red error styling
 * (that's apologetic and reads as a "failed" interaction). The brief simply
 * publishes a short "Editor's note" explaining that the question falls
 * outside what a research tool answers.
 */
import { motion } from "framer-motion";

interface RefusalNoteProps {
  reason: string;
}

export function RefusalNote({ reason }: RefusalNoteProps) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
    >
      <div className="label mb-3">Editor's note</div>
      <p className="font-serif text-[1.06rem] leading-relaxed text-ink-soft max-w-prose">
        {reason}
      </p>
      <p className="font-serif italic text-sm text-ink-muted mt-3 max-w-prose">
        FinStock is a research tool, not a registered advisor. It will not produce
        personalised buy/sell recommendations, claims of guaranteed returns, or
        anything that depends on non-public information.
      </p>
    </motion.section>
  );
}
