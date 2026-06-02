/**
 * What the user sees on first load — no chat history.
 *
 * Treated as a "Today's questions" rail, like the front page of a quiet
 * newsroom. Six suggested queries in two columns, each rendered as a
 * one-line editorial entry (not a button or card).
 */
import { motion } from "framer-motion";

interface EmptyStateProps {
  onPick: (query: string) => void;
}

const PROMPTS: { kicker: string; query: string }[] = [
  { kicker: "Equities · India", query: "How is Reliance trading today?" },
  { kicker: "Equities · US", query: "Give me a full analysis of NVIDIA — fundamentals, technicals, latest news" },
  { kicker: "Concept", query: "What is RSI in technical analysis?" },
  { kicker: "Concept · India", query: "How does a mutual fund SIP work in India?" },
  { kicker: "News", query: "Latest banking sector news in India" },
  { kicker: "Macro · US", query: "What's the current US Fed funds rate?" },
];

export function EmptyState({ onPick }: EmptyStateProps) {
  return (
    <section>
      <div className="label mb-4">Today's questions</div>
      <ul className="grid sm:grid-cols-2 gap-x-10 gap-y-3">
        {PROMPTS.map((p, i) => (
          <motion.li
            key={i}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.32, delay: i * 0.04, ease: "easeOut" }}
          >
            <button
              onClick={() => onPick(p.query)}
              className="
                group text-left w-full py-2
                border-b border-ink/10 hover:border-masthead
                transition-colors duration-200
              "
            >
              <div className="label">{p.kicker}</div>
              <div className="font-serif text-[1.02rem] text-ink-soft group-hover:text-ink leading-snug mt-0.5">
                {p.query}
              </div>
            </button>
          </motion.li>
        ))}
      </ul>
    </section>
  );
}
