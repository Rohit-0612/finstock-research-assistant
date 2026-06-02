/**
 * News rail — a vertical list of recent headlines.
 *
 * Visual treatment is intentionally close to a wire-service feed: title in
 * sans, source + date in a small caps label, dek (summary) trimmed to two
 * lines, opening link on click.
 */
import { motion } from "framer-motion";
import { ExternalLink } from "lucide-react";
import type { NewsBundle } from "../types";
import { shortDate } from "../lib/format";

interface NewsRailProps {
  news: NewsBundle | undefined;
}

export function NewsRail({ news }: NewsRailProps) {
  if (!news || (news.items.length === 0 && !news.macro_context)) return null;

  return (
    <section>
      <div className="label mb-3">Recent news</div>

      {news.macro_context && (
        <div className="mb-4 text-sm font-sans">
          <span className="label mr-2">Macro</span>
          <span className="font-mono num text-ink-soft">{news.macro_context}</span>
        </div>
      )}

      <ul className="divide-y divide-ink/10">
        {news.items.map((item, i) => (
          <motion.li
            key={i}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.3, delay: Math.min(i * 0.04, 0.3) }}
            className="py-3"
          >
            <a
              href={item.url || "#"}
              target="_blank"
              rel="noopener noreferrer"
              className="group block"
            >
              <div className="flex items-baseline justify-between gap-4">
                <div className="label">{item.source}</div>
                <div className="label text-ink-faint">{shortDate(item.published_at)}</div>
              </div>
              <div className="font-sans text-[0.98rem] leading-snug text-ink mt-0.5 group-hover:underline decoration-1 underline-offset-2">
                {item.title}
                {item.url && (
                  <ExternalLink
                    size={11}
                    className="inline-block ml-1 -mt-0.5 text-ink-faint group-hover:text-masthead transition-colors"
                  />
                )}
              </div>
              {item.summary && (
                <div className="text-[0.86rem] text-ink-muted mt-1 line-clamp-2">
                  {item.summary}
                </div>
              )}
            </a>
          </motion.li>
        ))}
      </ul>
    </section>
  );
}
