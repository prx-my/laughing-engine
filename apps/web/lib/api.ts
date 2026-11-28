// Shapes the API returns, and one fetch helper that sends signed-out users back to /login.

export type Project = { slug: string; title: string; repo: string; private?: boolean };
export type Tool = { name: string; status: "pending" | "running" | "completed" | "error" | string; target: string | null };
export type Message = { id: string; who: "you" | "bot"; text: string; tools?: Tool[]; error?: string };
export type Permission = { id: string; action: string; resources: string[]; message?: string | null };
export type Chat = { messages: Message[]; permissions: Permission[]; busy: boolean };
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
