/**
 * Newspaper-style masthead. No logo image — typography is the logo.
 *
 *   FINSTOCK · RESEARCH                          Thu, 16 May 2026
 *   ──────────────────────────────────────────────────────────────  (ink-red hairline)
 *
 * The red rule is the only chrome accent in the entire app. Everything else
 * is paper and ink.
 */
import { fmtDate } from "../lib/format";

interface MastheadProps {
  threadId: string;
}

export function Masthead({ threadId }: MastheadProps) {
  return (
    <header className="border-b border-masthead/90">
      <div className="mx-auto max-w-brief px-6 pt-10 pb-3 flex items-end justify-between gap-6">
        <div>
          <div className="font-serif text-3xl font-semibold tracking-tightest leading-none">
            FinStock
          </div>
          <div className="mt-1 label">Research · Issue {threadId.slice(-6)}</div>
        </div>
        <div className="text-right">
          <div className="font-serif italic text-sm text-ink-soft">{fmtDate(Date.now())}</div>
          <div className="mt-1 label">Research note · not advice</div>
        </div>
      </div>
      <div className="mx-auto max-w-brief px-6">
        <div className="h-px bg-masthead" />
        <div className="h-px bg-masthead mt-[3px]" />
      </div>
    </header>
  );
}
