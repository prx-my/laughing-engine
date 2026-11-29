// Shapes the API returns, and one fetch helper that sends signed-out users back to /login.

export type ChatSummary = { id: string; slug: string; title: string; status: string; updated_at: string };
// A project as anyone with its link sees it (no sign-in needed).
export type PublicProject = { slug: string; title: string; repo: string; can_write: boolean; signed_in: boolean; chats: ChatSummary[] };
export type Project = { slug: string; title: string; repo: string; private?: boolean; chats?: ChatSummary[] };
// A step of the agent's work, as the server describes it: a plain label, never a path or command.
export type Tool = { label: string; status: "pending" | "running" | "completed" | "error" | null };
type Shots = { before: Record<"desktop" | "mobile", string>; after: Record<"desktop" | "mobile", string> };
// Cards are drawn from the agent's calls to our tools (show_preview → preview, publish → live).
export type Card =
  | { kind: "preview"; status: string; n?: number; path?: string; summary?: string; shots?: Shots; error?: string }
  | { kind: "live"; status: string; pushed?: boolean; live_url?: string | null; github_url?: string; state?: string; error?: string;
      site?: "shopify" | "wordpress" } // a store or site: publishing already put it on the real site
  | { kind: "experiment"; status: string; state?: "ready" | "running"; goal?: string; metrics?: MetricName[]; error?: string }
  | { kind: "visitors"; status: string; sent?: number; planned?: number; simulated?: boolean; now?: Tally; new?: Tally;
      round?: number; rounds?: number; minutes_left?: number; error?: string }
  | ({ kind: "results"; status: string; error?: string; goal?: string; updated_now?: boolean; next_update_minutes?: number;
      rounds?: Rounds | null } & Partial<Results>)
  | { kind: "shipped"; status: string; winner?: "new" | "current"; error?: string }
  | { kind: "merged"; status: string; pr_url?: string; site_url?: string | null; error?: string }
  | { kind: "report"; status: string; url?: string; title?: string; error?: string };
export type Tally = { visitors: number; conversions: number };
// What a test counts, in the person's words: the main goal first, then watch-outs.
export type MetricName = { label: string; role: "goal" | "watch"; kind?: "occurrence" | "count" | "sum" | "mean"; better?: "more" | "less" };
export type MetricSide = { visitors: number; total: number; per_visitor: number | null };
export type MetricResult = MetricName & {
  now: MetricSide; new: MetricSide; chance_to_win: number | null; lift: number | null;
  lift_low: number | null; lift_high: number | null; state: string; reading?: string;
  unit?: string | null; money?: { unit: string; per_visitor: number; per_1000: number; per_month?: number; text: string } | null;
};
export type Rounds = { sent: number; total: number; next_in_minutes: number | null };
export type Snapshot = {
  at: string; visitors_now: number; visitors_new: number;
  metrics: { now: number | null; new: number | null; chance_to_win: number | null; lift: number | null; lift_low: number | null; lift_high: number | null }[];
};
export type Side = { visitors: number; conversions: number; rate: number | null };
export type Results = {
  badge: "collecting" | "winner" | "loser" | "leaning" | "leaning-current" | "tied" | "untrusted" | "careful";
  sentence: string;
  now: Side;
  new: Side;
  chance_to_win: number | null;
  lift: number | null;
  lift_low: number | null;
  lift_high: number | null;
  split_ok: boolean;
  as_of: string | null;
  metrics?: MetricResult[];
  outlook?: { text: string; towards: "new" | "current" | null; visitors?: number; minutes?: number } | null;
};
export type Over = { at: string; now: number; new: number };
export type TestRow = {
  chat_id: string;
  chat_slug: string;
  title: string;
  goal: string | null;
  metrics?: MetricName[];
  history?: Snapshot[];
  rounds?: Rounds | null;
  status: "ready" | "running" | "shipped";
  results: (Results & { conversions_over_time?: Over[]; visitors_over_time?: Over[]; next_update_minutes?: number }) | null;
  live_url: string | null;
  started_at: string;
  updated_at: string;
};
export type ProjectResults = { project: { slug: string; title: string }; tests: TestRow[]; has_data: boolean };
export type Message = { id: string; who: "you" | "bot"; text: string; tools?: Tool[]; cards?: Card[]; error?: string; check?: string };
export type Permission = { id: string; message: string };
export type ChatMeta = {
  id: string;
  slug: string;
  title: string;
  project: string;
  project_title: string;
  status: string;
  live_url: string | null;
  owner: string | null; // null for a visitor without an account
  can_write: boolean;
};
export type QuestionField = {
  key: string;
  title: string | null;
  description: string | null;
  options: { value: string; label: string; description: string | null }[];
  custom: boolean;
  multiple: boolean;
};
export type Question = { id: string; fields: QuestionField[] };
export type ExperimentState = {
  goal: string | null;
  metrics?: MetricName[];
  history?: Snapshot[];
  rounds?: Rounds | null;
  status: "ready" | "running" | "shipped";
  results: (Results & { next_update_minutes?: number }) | null;
  updated_at: string;
};
// What Twig is doing in the background, live (times are unix seconds). The server writes every word.
export type ActivitySource = "flagsmith" | "vercel" | "host";
export type ActivityStatus = {
  source: ActivitySource;
  state: "working" | "waiting" | "done" | "failed";
  headline: string;
  log: { at: number; text: string }[]; // newest first
  next: { label: string; at: number }[];
  progress: { done: number; total: number; label: string } | null;
  eta: { visitors_in_at?: number; final_at: number; label?: string } | null;
  started_at?: number | null;
  dashboard_url?: string; // Flagsmith: the flag in the team's dashboard
  can_start?: boolean; // Flagsmith: set up and waiting for the go-ahead
};
export type Activity = { flagsmith: ActivityStatus | null; build: ActivityStatus | null };
export type Chat = {
  chat?: ChatMeta;
  messages: Message[];
  permissions: Permission[];
  questions?: Question[];
  experiment?: ExperimentState | null; // kept fresh by the server, pushed over the event stream
  activity?: Activity;
  busy: boolean;
};

/** Tell the sidebar its chat list changed (new chat, new title). */
export const chatsChanged = () => window.dispatchEvent(new Event("le:chats"));
export type Me = { email: string; name?: string | null; picture?: string | null };

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
  });
  if (res.status === 401) {
    window.location.href = "/auth/logout";
    throw new Error("signed out");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export type WordPressSite = { site: string; name: string | null; since: string; project: string | null };
export type WordPressStatus = { configured: boolean; sites: WordPressSite[] };
// embed_on: is the Twigs app embed switched on in the live theme (null = couldn't check)
export type ShopifyStore = {
  shop: string; has_password: boolean; since: string; project: string | null; embed_on: boolean | null; turn_on_url: string | null;
};
export type ShopifyStatus = { configured: boolean; stores: ShopifyStore[] };
export type WhatsAppStatus = { configured: boolean; connected: boolean; phone?: string | null; since?: string | null };
export type WhatsAppCode = { code: string; minutes: number; number: string | null; open_url: string | null };
export type VercelStatus = {
  configured: boolean;
  connected: boolean;
  account?: string | null;
  team?: boolean;
  since?: string;
  projects?: { project: string; title: string; vercel_project: string | null; error: string | null }[];
};
export type GitHubStatus = { configured: boolean; connected: boolean; expired?: boolean; login?: string; since?: string };
export type Repo = {
  full_name: string;
  name: string;
  private: boolean;
  description: string | null;
  pushed_at: string | null;
  can_push: boolean;
  project: string | null;
};
