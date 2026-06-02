/**
 * Numbered sources list — collapsible dropdown by default.
 *
 * Citations are addressable by `#src-{n}` so inline `[n]` markers in the
 * Notes / Takeaways / Tables scroll to them. Clicking such a marker also
 * auto-opens the <details> element so the destination is visible.
 *
 * Default: open if 3 or fewer citations (low cognitive cost to show);
 * closed otherwise so the brief stays scannable. Reader can toggle.
 */
import { useEffect, useRef } from "react";
import type { Citation } from "../types";

interface SourcesProps {
  citations: Citation[];
}

export function Sources({ citations }: SourcesProps) {
  const detailsRef = useRef<HTMLDetailsElement>(null);

  // Open the dropdown automatically when a [n] marker is clicked, so the
  // hash-anchor scroll has something to land on.
  useEffect(() => {
    const handler = () => {
      if (window.location.hash.startsWith("#src-") && detailsRef.current) {
        detailsRef.current.open = true;
      }
    };
    window.addEventListener("hashchange", handler);
    return () => window.removeEventListener("hashchange", handler);
  }, []);

  if (citations.length === 0) return null;

  const defaultOpen = citations.length <= 3;

  return (
    <details
      ref={detailsRef}
      open={defaultOpen}
      className="group border-t border-ink/15 pt-3"
    >
      <summary className="label cursor-pointer select-none flex items-center justify-between hover:text-ink transition-colors">
        <span>Sources · {citations.length}</span>
        <span
          aria-hidden
          className="font-mono num text-ink-muted transition-transform group-open:rotate-90"
        >
          ›
        </span>
      </summary>
      <ol className="text-sm font-sans space-y-1.5 text-ink-soft mt-3">
        {citations.map((c, i) => (
          <li id={`src-${i + 1}`} key={i} className="flex gap-2 scroll-mt-16">
            <span className="font-mono num text-ink-muted shrink-0 w-5">{i + 1}.</span>
            <span className="leading-snug">
              <span className="text-ink">{c.claim}</span>
              <span className="text-ink-muted"> — {c.source}</span>
              {c.url && (
                <>
                  {" "}
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-masthead hover:underline"
                  >
                    link
                  </a>
                </>
              )}
            </span>
          </li>
        ))}
      </ol>
    </details>
  );
}
