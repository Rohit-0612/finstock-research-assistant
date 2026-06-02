/**
 * Stream-error rendering. Distinct from RefusalNote (which is editorial)
 * because a failed stream is an *infrastructure* problem, not a content
 * one — the reader needs to know the system didn't answer, not that the
 * question was refused.
 *
 * Visual tone stays editorial: thin amber rule, label, plain prose. No
 * red alert chrome.
 */
import { motion } from "framer-motion";

interface ErrorNoteProps {
  kind: "network" | "server";
  message: string;
}

export function ErrorNote({ kind, message }: ErrorNoteProps) {
  const headline =
    kind === "network"
      ? "The research server is unreachable."
      : "The research server returned an error before composing a brief.";
  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="border-l-2 border-amber-700/60 pl-4"
    >
      <div className="label mb-3 text-amber-800/80">Stream interrupted</div>
      <p className="font-serif text-[1.06rem] leading-relaxed text-ink max-w-prose">
        {headline}
      </p>
      <p className="font-mono text-xs text-ink-muted mt-3 max-w-prose break-words">
        {message}
      </p>
      <p className="font-serif italic text-sm text-ink-muted mt-3 max-w-prose">
        No answer was produced. Try the question again, or check the backend
        logs if this persists.
      </p>
    </motion.section>
  );
}
