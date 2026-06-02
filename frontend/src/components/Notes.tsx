/**
 * The "Notes" section — the heart of the brief.
 *
 * Renders Markdown so the LLM can emit proper formatting: paragraphs,
 * `- bulleted` lists, `**bold**` emphasis. Each element is styled to match
 * the editorial paper-cream theme: Newsreader serif for prose, dropcap on
 * the first paragraph, ink-red superscript citation markers, hairline
 * bullet markers.
 *
 * Inline `[1]`, `[2]` citation markers from the LLM are converted into
 * clickable superscripts that scroll to the matching numbered Source entry
 * (see `Sources.tsx`).
 */
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Components } from "react-markdown";
import { motion } from "framer-motion";
import { useMemo, type ReactNode } from "react";

interface NotesProps {
  body: string;
}

// Convert `[1]` / `[2]` etc. into clickable superscripts inside any text run.
function citationsInText(text: string, key: string): ReactNode {
  const parts: ReactNode[] = [];
  const re = /\[(\d+)\]/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let idx = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index));
    const n = m[1];
    parts.push(
      <a key={`${key}-c-${idx++}`} href={`#src-${n}`}>
        <sup className="cite">[{n}]</sup>
      </a>,
    );
    last = re.lastIndex;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts.length === 1 ? parts[0] : <>{parts}</>;
}

// Walks the React children tree and wraps string children with citationInText.
function withCitations(children: ReactNode, key: string): ReactNode {
  if (typeof children === "string") return citationsInText(children, key);
  if (Array.isArray(children)) {
    return children.map((child, i) =>
      typeof child === "string"
        ? citationsInText(child, `${key}-${i}`)
        : child,
    );
  }
  return children;
}

export function Notes({ body }: NotesProps) {
  // Belt-and-suspenders unescape in case any literal `\n` made it past the
  // backend sanitiser (e.g. from a cached older response).
  const cleaned = useMemo(
    () =>
      (body || "")
        .replace(/\\n/g, "\n")
        .replace(/\\t/g, "\t")
        .replace(/\\"/g, '"')
        .replace(/^[\s:\-—–•*#]+/, ""), // strip leading artifacts client-side too
    [body],
  );

  const components: Components = {
    p: ({ children }) => (
      <p className="font-serif text-[1.06rem] leading-[1.72] text-ink-soft mt-4 first:mt-0 first:first-letter:font-serif first:first-letter:text-5xl first:first-letter:font-semibold first:first-letter:float-left first:first-letter:mr-2 first:first-letter:leading-[0.92]">
        {withCitations(children, "p")}
      </p>
    ),
    ul: ({ children }) => (
      <ul className="font-serif text-[1.0rem] leading-[1.65] text-ink-soft my-4 space-y-1.5 pl-0">
        {children}
      </ul>
    ),
    ol: ({ children }) => (
      <ol className="font-serif text-[1.0rem] leading-[1.65] text-ink-soft my-4 space-y-1.5 pl-0 list-decimal list-inside">
        {children}
      </ol>
    ),
    li: ({ children }) => (
      <li className="flex gap-2 items-baseline">
        <span aria-hidden className="text-masthead select-none shrink-0">·</span>
        <span className="flex-1">{withCitations(children, "li")}</span>
      </li>
    ),
    strong: ({ children }) => (
      <strong className="font-semibold text-ink">{withCitations(children, "s")}</strong>
    ),
    em: ({ children }) => (
      <em className="italic">{withCitations(children, "e")}</em>
    ),
    code: ({ children }) => (
      <code className="font-mono text-[0.86em] bg-ink/[0.06] px-1 py-0.5 rounded">
        {children}
      </code>
    ),
    a: ({ href, children }) => (
      <a href={href} target="_blank" rel="noopener noreferrer" className="text-masthead hover:underline">
        {children}
      </a>
    ),
    // Block any headings — the editorial layout uses paragraph rhythm only.
    h1: ({ children }) => <p className="font-serif text-lg text-ink mt-5">{children}</p>,
    h2: ({ children }) => <p className="font-serif text-lg text-ink mt-5">{children}</p>,
    h3: ({ children }) => <p className="font-serif text-base text-ink mt-4">{children}</p>,
  };

  return (
    <motion.section
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <div className="label mb-3">Notes</div>
      <div className="max-w-prose">
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
          {cleaned}
        </ReactMarkdown>
      </div>
    </motion.section>
  );
}
