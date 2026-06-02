/**
 * Query composer. Auto-grows, submit on Enter (Shift+Enter = newline).
 * No glow, no gradient. A thin ink rule underlines the field; on focus, the
 * rule turns ink-red. That's the entire visual treatment.
 */
import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";

interface ComposerProps {
  onSubmit: (q: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function Composer({ onSubmit, disabled, placeholder }: ComposerProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  // Auto-size to content.
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 200) + "px";
  }, [value]);

  function handleKey(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (value.trim() && !disabled) {
        onSubmit(value.trim());
        setValue("");
      }
    }
  }

  return (
    <motion.form
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: "easeOut" }}
      onSubmit={(e) => {
        e.preventDefault();
        if (value.trim() && !disabled) {
          onSubmit(value.trim());
          setValue("");
        }
      }}
      className="relative"
    >
      <div className="label mb-2">Ask</div>
      <div className="group">
        <textarea
          ref={ref}
          rows={1}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={handleKey}
          disabled={disabled}
          placeholder={placeholder ?? "What would you like researched?"}
          className="
            w-full resize-none bg-transparent outline-none
            font-serif text-xl leading-relaxed
            placeholder:text-ink-faint placeholder:italic
            pb-3 disabled:opacity-50
          "
        />
        <div
          className="
            h-[2px] w-full bg-ink/15
            transition-colors duration-300
            group-focus-within:bg-masthead
          "
        />
      </div>
      <div className="mt-2 flex items-center justify-between">
        <div className="label">
          {disabled ? "Working…" : "Press Enter to submit · Shift+Enter for newline"}
        </div>
        <button
          type="submit"
          disabled={disabled || !value.trim()}
          className="
            font-sans text-xs uppercase tracking-[0.18em] font-semibold
            border border-ink/80 px-3 py-1.5
            hover:bg-ink hover:text-paper
            transition-colors duration-200
            disabled:opacity-30 disabled:hover:bg-transparent disabled:hover:text-ink
          "
        >
          Submit
        </button>
      </div>
    </motion.form>
  );
}
