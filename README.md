# FinStock Research Assistant

Multi-agent research tool for retail investors covering Indian (NSE/BSE) and
US (NYSE/NASDAQ) markets. Aggregates market data, news, technical indicators,
and investor-education material so users can make their own informed decisions.

> **Not financial advice.** This system is a research aid. It cites sources for
> every data point and refuses to produce predictive or advisory output.

## Architecture (5 LangGraph nodes)

```
        ┌────────────────────────────────────────┐
User -->│ 1. Guardrail + Query Analyzer (LLM)    │
        └──────────────┬─────────────────────────┘
                       │ routing plan
                       ▼
        ┌────────────────────────────────────────┐
        │ 2. Supervisor (parallel fanout)        │
        └─┬───────────┬──────────────┬───────────┘
          │           │              │
          ▼           ▼              ▼
   ┌────────────┐┌─────────┐  ┌─────────────┐
   │ 3a. Market ││ 3b. News│  │ 3c. Knowledge│
   │  Data      ││  (RSS+  │  │  RAG (BM25 + │
   │ (no LLM)   ││ Finnhub)│  │  dense, RRF) │
   └────────────┘└─────────┘  └─────────────┘
          │           │              │
          └───────────┴──────────────┘
                       ▼
        ┌────────────────────────────────────────┐
        │ 4. Synthesis + Output Guardrail (LLM)  │
        └────────────────────────────────────────┘
                       │
                       ▼
                 Cited answer
```

Memory: LangGraph `MemorySaver`, `thread_id` keyed, for multi-turn.

## Stack

| Layer | Choice |
|---|---|
| Orchestration | LangGraph (supervisor + parallel fanout) |
| LLM gateway | OpenRouter free-tier chain (see below) |
| Market data | yfinance + nsepython fallback |
| News | Finnhub (US) + Google News RSS (IN) |
| Macro | FRED |
| Technicals | pandas-ta-classic |
| RAG | ChromaDB + BM25, RRF fusion via `EnsembleRetriever` |
| Embeddings | `BAAI/bge-small-en-v1.5` (CPU, 33M params) |
| Backend | FastAPI + SSE |
| Frontend | Vite + React + TypeScript + Tailwind + Framer Motion |
| Observability | LangSmith free tier |

## Setup

### One-time
```bash
# Python side
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                  # then fill in OPENROUTER_API_KEY + LANGCHAIN_API_KEY

# Build the knowledge base (one-shot — embeds the SEBI primer corpus)
python -m src.rag.ingest

# Frontend side
cd frontend
npm install
cd ..
```

### Run (two terminals)
```bash
# Terminal 1 — FastAPI streaming backend on :8000
uvicorn backend.server:app --reload --port 8000

# Terminal 2 — Vite dev server on :5173 (proxies /api to :8000)
cd frontend
npm run dev
```

Open <http://localhost:5173>.

## Eval harness

```bash
python -m evals.runner --schema-only       # validate test set
python -m evals.runner --guardrail-only    # routing accuracy
python -m evals.runner --full              # end-to-end (after pip install)
```

## Production build

```bash
cd frontend
npm run build                          # outputs frontend/dist/
# Then serve dist/ behind FastAPI (or any static host) and point fetch
# requests at the API origin.
```

## LLM choice

OpenRouter free-tier chain (auto-fallback via `with_fallbacks`):

| Role | Model | Why |
|---|---|---|
| Smart primary (synthesis, RAG) | `openrouter/owl-alpha` | 1M context, native tool use, strong structured-output quality without needing chain-of-thought |
| Smart fallback 1 | `deepseek/deepseek-chat-v3.1:free` | Different vendor; reasoning-capable for hard syntheses |
| Smart fallback 2 | `z-ai/glm-4.5-air:free` | Third vendor for real resilience |
| Smart fallback 3 | `openai/gpt-oss-120b:free` | Stable open-source option, reasoning-friendly |
| Fast path (guardrail) | `openai/gpt-oss-20b:free` | Cheap, fast routing JSON |

Picked on four criteria: structured-output quality, tool/function-calling
support, multi-vendor for real resilience, and free during the alpha
window. Owl Alpha is a stealth checkpoint — it can be renamed under its
lab's brand or pulled with little notice, so the fallback chain spans
three other vendors so the system degrades rather than dies.

Free-tier limits on Owl Alpha: ~200 req/day (1000/day with $10 credit).
Other free models follow standard OpenRouter free-tier limits.

## Design

The UI is deliberately not a chat interface. Each query produces a
**research brief** — an editorial composition with a serif body
(Newsreader), tabular monospaced numbers (JetBrains Mono), and a thin
ink-red rule under the masthead. Citations appear as numbered sources at
the foot of the brief, addressable by `[n]` superscript markers in the
prose. Animations (Framer Motion) are restrained: brief mounts fade up
8px in 280ms, words reveal in a slow stagger, the agent trace ticks in
with an SVG stroke draw. No gradients, no glass-morphism, no glowing
accents — the data is the only colour on the page.

## Security

- **Rotate Finnhub + FRED + OpenRouter + LangSmith keys after build** —
  they were shared in plaintext chat and may live in logs/transcripts.
- `.env` is gitignored; never commit it.
- **Owl Alpha logs prompts/completions.** OpenRouter stealth alphas are
  free in exchange for training-data logging. FinStock sends no PII or
  proprietary data — only the user's natural-language query and the
  pre-fetched market/news context — but this trade-off is explicit and
  worth surfacing in any interview discussion. If the project moves to
  production-sensitive data, swap the primary to a non-logged provider
  (the fallback chain already includes three) by editing
  `src/config.py:model_smart`.

## Knowledge corpus (RAG)

The repo ships with three short markdown primers in `data/knowledge/` so
the RAG node has something to retrieve out of the box. For real
demo-quality answers on `concept_q` and `full_analysis`, expand the
corpus with SEBI investor-education PDFs:

1. Download 3–5 SEBI investor-education PDFs (RBI / SEBI publish these
   under open-distribution terms — start with the SEBI "Investor
   Charter" and "Beware of Stock Tips" pamphlets).
2. Drop them into `data/knowledge/` (alongside the existing `*.md`
   files; the ingester picks up both).
3. Run `python -m src.rag.ingest`. **This step uses a CPU embedding
   model (bge-small, 33M params) and takes 30s–2min depending on PDF
   count. On a MacBook Air M2, close heavy apps first to keep the
   fans quiet — embeddings are persisted to `data/chroma_db/` and not
   recomputed afterward.**
