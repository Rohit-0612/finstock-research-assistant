/** Mirror of the backend Pydantic schemas. Kept thin and explicit. */

export type Exchange = "NSE" | "BSE" | "NYSE" | "NASDAQ" | "UNKNOWN";

export type AgentName = "market" | "news" | "rag";

export type Intent =
  | "price_check"
  | "full_analysis"
  | "concept_q"
  | "news_check"
  | "macro_q"
  | "dangerous"
  | "unknown";

export type PipelineNode =
  | "guardrail"
  | "supervisor"
  | "market"
  | "news"
  | "rag"
  | "synthesis";

export interface Ticker {
  symbol: string;
  exchange: Exchange;
}

export interface ChartSpec {
  title: string;
  kind: "price" | "rsi" | "macd";
  spec: { data: any[]; layout: any };
}

export interface TechnicalIndicators {
  rsi_14: number | null;
  macd: number | null;
  macd_signal: number | null;
  macd_hist: number | null;
  bb_upper: number | null;
  bb_middle: number | null;
  bb_lower: number | null;
  sma_50: number | null;
  sma_200: number | null;
}

export interface MarketSnapshot {
  ticker: Ticker;
  price: number | null;
  prev_close: number | null;
  change: number | null;
  change_pct: number | null;
  day_low: number | null;
  day_high: number | null;
  week_52_low: number | null;
  week_52_high: number | null;
  volume: number | null;
  avg_volume: number | null;
  pe_ratio: number | null;
  market_cap: number | null;
  currency: string | null;
  indicators: TechnicalIndicators;
  indicator_readings: string[];
  charts: ChartSpec[];
  source: string;
  as_of: string;
  errors: string[];
}

export interface NewsItem {
  title: string;
  summary: string;
  url: string;
  source: string;
  published_at: string | null;
  tickers_mentioned: string[];
}

export interface NewsBundle {
  items: NewsItem[];
  macro_context: string | null;
  sector_context: string | null;
  as_of: string;
  errors: string[];
}

export interface RAGChunk {
  text: string;
  source: string;
  page: number | null;
  score: number;
}

export interface RAGResult {
  query: string;
  chunks: RAGChunk[];
  method: string;
  as_of: string;
  errors: string[];
}

export interface Citation {
  claim: string;
  source: string;
  url: string | null;
}

export interface KeyValue {
  label: string;
  value: string;
  sub: string | null;
}

export interface DataTable {
  title: string;
  columns: string[];
  rows: string[][];
  note: string | null;
}

export interface ComparisonItem {
  label: string;
  value: number;
  unit: string | null;
}

export interface Comparison {
  title: string;
  items: ComparisonItem[];
  note: string | null;
}

export interface SynthesisOutput {
  key_takeaways: string[];
  at_a_glance: KeyValue[];
  answer: string;
  tables: DataTable[];
  comparisons: Comparison[];
  caveats: string[];
  citations: Citation[];
  disclaimer: string;
  data_as_of: string;
  blocked: boolean;
  block_reason: string | null;
  confidence: "low" | "medium" | "high";
}

export interface GuardrailDecision {
  is_safe: boolean;
  intent: Intent;
  tickers: Ticker[];
  agents_needed: AgentName[];
  reason: string;
}

export interface FinalState {
  guardrail?: GuardrailDecision;
  market?: MarketSnapshot[];
  news?: NewsBundle;
  rag?: RAGResult;
  synthesis?: SynthesisOutput;
}

/** A single research brief as displayed in the UI. */
export interface BriefRecord {
  id: string;
  query: string;
  askedAt: number; // epoch ms
  state: FinalState;
  // For the in-flight phase before `complete` arrives.
  stages?: StageProgress[];
  // Set when the stream failed (network, server, or graph error). When
  // present, the Brief renders a real error card instead of a fake answer.
  error?: { kind: "network" | "server"; message: string };
}

export interface StageProgress {
  node: PipelineNode;
  status: "running" | "done";
  startedAt: number;
  endedAt?: number;
}

export interface SSEMessage {
  event: "stage" | "complete" | "error" | "token";
  data: any;
}
