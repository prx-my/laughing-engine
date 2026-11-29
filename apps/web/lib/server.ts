import type { Me, Project, PublicProject, WhatsAppStatus } from "./api";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";

/** A project as its shared link shows it (anyone can read it). null = there's no such project. */
export async function fetchProject(slug: string, cookie: string): Promise<PublicProject | null> {
  const res = await fetch(`${API}/api/projects/${encodeURIComponent(slug)}`, { headers: { cookie }, cache: "no-store" });
  if (res.status === 404 || res.status === 400) return null;
  if (!res.ok) throw new Error(`project: ${res.status}`);
  return res.json();
}

/** Where a chat's test is on Flagsmith's own (read-only, shared) dashboard; null before there's a test. */
export async function fetchFlagsmithUrl(chatId: string, cookie: string): Promise<string | null> {
  const res = await fetch(`${API}/api/chats/${encodeURIComponent(chatId)}/dashboard`, { headers: { cookie }, cache: "no-store" });
  if (!res.ok) return null;
  return ((await res.json()) as { flagsmith_url?: string | null }).flagsmith_url ?? null;
}

/** The signed-in user's projects, read server-side with their cookie. null = not signed in. */
export async function fetchProjects(cookie: string): Promise<Project[] | null> {
  const res = await fetch(`${API}/api/projects`, { headers: { cookie }, cache: "no-store" });
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`projects: ${res.status}`);
  return res.json();
}

export async function fetchRailAccount(cookie: string) {
  async function read<T>(path: "/api/me" | "/api/whatsapp"): Promise<T | undefined> {
    try {
      const res = await fetch(`${API}${path}`, { headers: { cookie }, cache: "no-store" });
      if (res.ok) return await res.json();
    } catch {
      // The sidebar can retry either status after hydration.
    }
  }

  const [me, whatsapp] = await Promise.all([
    read<Me>("/api/me"),
    read<WhatsAppStatus>("/api/whatsapp"),
  ]);
  return { email: me?.email, whatsapp };
}

export async function fetchProjectWorkspace(slug: string, cookie: string, hasSession: boolean) {
  const [project, projects, account] = await Promise.all([
    fetchProject(slug, cookie),
    hasSession ? fetchProjects(cookie).catch(() => null) : null,
    hasSession ? fetchRailAccount(cookie) : undefined,
  ]);
  return { project, initialProjects: projects ?? undefined, initialAccount: account };
}
