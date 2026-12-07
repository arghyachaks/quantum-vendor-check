export type Ev = { type: string; [k: string]: any };
export type Todo = { content: string; status: "pending" | "in_progress" | "completed" };

export type Evidence = { ref: string; quote: string };
export type Answer = { status: "answered" | "partial" | "not_answered"; answer: string; evidence: Evidence[]; note?: string };
export type Question = { id: string; text: string; critical?: boolean };
export type Phase = { id: string; name: string; questions: Question[] };
export type Endpoint = {
  kind: string; host: string; reachable: boolean; tls_version: string; pq_groups: string[]; pq_key_exchange: boolean;
  certificate: { signature_algorithm?: string; key_type?: string; post_quantum?: boolean };
};
export type Finding = { severity: "high" | "medium" | "info"; kind: string; title: string; detail: string; evidence: Evidence[] };
export type Score = {
  score: number; grade: string; label: string; documents: number; observed: number | null; penalty: number;
  phases: Record<string, number>; counts: { answered: number; partial: number; not_answered: number };
};
export type Assessment = {
  id: string; vendor: { name: string; domains: string[]; mail_domain: string }; documents: string[]; recorded: boolean;
  questions: { phases: Phase[] }; scan: { endpoints: Endpoint[]; summary: Record<string, any> } | null;
  answers: Record<string, Answer>; findings: Finding[] | null; score: Score | null;
  email: { subject: string; body: string; status: "awaiting_approval" | "approved" | "rejected" } | null; model?: string;
};
export type Status = { version: string; provider: string; label: string; model: string; local: boolean; ready: boolean; deepagents: boolean; reason: string; mode: "agent" | "fallback" };
export type ProviderInfo = { label: string; model: string; base_url: string; needs_key: boolean; local: boolean };
export type Settings = { provider: string; label: string; model: string; base_url: string; api_version: string; has_key: boolean; local: boolean; providers: Record<string, ProviderInfo> };
export type ThreadItem = { id: string; title: string; created: string; score: number | null; grade: string | null; running?: boolean };
export type Message = { role: "user" | "assistant"; text: string; events?: Ev[]; running?: boolean; run?: string; interrupted?: boolean };
export type RunInfo = { id: string; status: string; kind: string; started: number; events: number; seconds: number };
export type Thread = { id: string; title: string; messages: Message[]; uploads: string[]; assessment: Assessment | null; pending: any; run: RunInfo | null };
