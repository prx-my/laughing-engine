import type { Project, PublicProject } from "./api";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";

/** A project as its shared link shows it (anyone can read it). null = there's no such project. */
export async function fetchProject(slug: string, cookie: string): Promise<PublicProject | null> {
  const res = await fetch(`${API}/api/projects/${encodeURIComponent(slug)}`, { headers: { cookie }, cache: "no-store" });
  if (res.status === 404 || res.status === 400) return null;
  if (!res.ok) throw new Error(`project: ${res.status}`);
  return res.json();
}

/** The signed-in user's projects, read server-side with their cookie. null = not signed in. */
export async function fetchProjects(cookie: string): Promise<Project[] | null> {
  const res = await fetch(`${API}/api/projects`, { headers: { cookie }, cache: "no-store" });
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`projects: ${res.status}`);
  return res.json();
}
