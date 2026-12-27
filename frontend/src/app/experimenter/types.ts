import type { Book, Conversation } from "@/lib/types";

export const PROVIDERS = {
  anthropic: "Claude (Anthropic)",
  openai: "GPT (OpenAI)",
  gemini: "Gemini (Google)",
  openrouter: "OpenRouter",
} as const;
export type ProviderId = keyof typeof PROVIDERS;
export const providerName = (id: string) => PROVIDERS[id as ProviderId] ?? id;

export type ModelChoice = { provider: ProviderId; model: string; enabled: boolean };
export type AISettings = {
  fallback_enabled: boolean;
  chat: ModelChoice[];
  search: ModelChoice[];
  max_web_searches: number;
};
export type Limits = {
  messages_per_reader: number;
  searches_per_reader: number;
  swaps_per_reader: number;
  searches_total: number;
  spend_total_usd: number;
};
export type KeyStatus = {
  name: ProviderId | "signup";
  source: "console" | "environment" | "unreadable" | "none";
  hint: string;
  in_environment: boolean;
};
export type Settings = {
  ai: AISettings;
  limits: Limits;
  keys: KeyStatus[];
  can_save_keys: boolean;
  demo: boolean;
  storage_is_temporary: boolean;
  suggested_models: Record<ProviderId, string[]>;
  prices: Record<ProviderId, Record<string, [number, number]>>;
};

export type Prompt = {
  name: string;
  body: string;
  default: string;
  fixed_rules: string;
  versions: { id: number; body: string; active: boolean; created_at: number }[];
};

type Totals = {
  calls: number;
  errors: number;
  fallbacks: number;
  input_tokens: number;
  output_tokens: number;
  web_searches: number;
  cost_usd: number;
  avg_latency_ms: number;
};
export type Usage = {
  days: number;
  totals: Totals;
  by_model: (Totals & { provider: string; model: string })[];
  by_day: { day: string; calls: number; cost_usd: number }[];
  activity: { readers: number; messages: number; searches: number; swaps: number };
  recent: {
    id: number;
    created_at: number;
    reader: string | null;
    task: string;
    provider: string;
    model: string;
    status: "ok" | "error";
    error: string | null;
    fallback_index: number;
    input_tokens: number;
    output_tokens: number;
    web_searches: number;
    cost_usd: number;
    cost_basis: "reported" | "listed" | "assumed";
    latency_ms: number;
  }[];
};

export type ReaderRow = {
  id: string;
  name: string;
  email: string;
  disabled: boolean;
  created_at: number;
  last_seen_at: number | null;
  conversations: number;
  searches: number;
  cost_usd: number;
};
export type ReaderConversation = Conversation & {
  sets: {
    id: string;
    status: string;
    portrait: string | null;
    feedback: string | null;
    error: string | null;
    created_at: number;
    books: { title: string; author: string; match: number; relevance: string; swapped: boolean }[];
  }[];
};

export type Comparison = {
  id: string;
  profile: string;
  status: "running" | "done";
  created_at: number;
  results: {
    provider: ProviderId;
    model: string;
    status: "running" | "done" | "failed";
    error?: string;
    portrait?: string;
    books?: Book[];
    cost_usd?: number;
    latency_ms?: number;
  }[];
};

export const usd = (value: number) =>
  value === 0 ? "$0" : value < 0.01 ? "<$0.01" : `$${value.toFixed(2)}`;
export const seconds = (ms: number) => `${(ms / 1000).toFixed(ms < 10_000 ? 1 : 0)} s`;
export const count = (value: number) => value.toLocaleString("en-US");
export const when = (epoch: number) =>
  new Date(epoch * 1000).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
