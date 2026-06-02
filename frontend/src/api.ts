/**
 * SSE client.
 *
 * EventSource only supports GET, so we use fetch + ReadableStream and parse
 * the SSE wire format manually. The grammar is simple enough that a
 * dependency would be wasteful.
 */
import type { SSEMessage } from "./types";

const API_BASE = "/api";

export async function* streamQuery(
  query: string,
  threadId: string,
  signal?: AbortSignal,
): AsyncGenerator<SSEMessage> {
  const res = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ query, thread_id: threadId }),
    signal,
  });
  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });

    // SSE: events end on a blank line. The wire format may use CRLF, LF, or
    // CR line terminators (per the spec). Normalise CRLF -> LF so we can
    // split on a single canonical "\n\n" boundary.
    buf = buf.replace(/\r\n/g, "\n").replace(/\r/g, "\n");

    let idx: number;
    while ((idx = buf.indexOf("\n\n")) !== -1) {
      const block = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      const parsed = parseBlock(block);
      if (parsed) yield parsed;
    }
  }
}

function parseBlock(block: string): SSEMessage | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith(":")) continue; // SSE comment / keepalive
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return null;
  const raw = dataLines.join("\n");
  try {
    return { event: event as SSEMessage["event"], data: JSON.parse(raw) };
  } catch {
    return { event: event as SSEMessage["event"], data: raw };
  }
}

export async function newThread(): Promise<string> {
  const r = await fetch(`${API_BASE}/threads`, { method: "POST" });
  const j = await r.json();
  return j.thread_id;
}
