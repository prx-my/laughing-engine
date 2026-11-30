"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, type GitHubStatus, type Me, type Project, type WhatsAppStatus } from "@/lib/api";
import { BrandMark } from "./activity";
import { ChevronLeft, Plus } from "./icons";

// The left rail: each project (one per repo) with its chats nested under it, newest first,
// like a coding agent's sidebar. Below 768px it is a slim top bar with the list behind a toggle.

const STATUS: Record<string, string> = { previewing: "preview ready", published: "live", merged: "on the real site" };

function ProjectList({ projects, project, chat }: { projects: Project[] | null | undefined; project: string; chat: string }) {
  if (projects === undefined) return <p className="rail-who" role="status">Loading projects…</p>;
  if (projects === null) return <p className="rail-who" role="status">Couldn’t load projects.</p>;
  if (!projects.length) return <p className="rail-who">No projects yet.</p>;
  return (
    <ul className="rail-list">
      {projects.map((p) => {
        const open = p.slug === project;
        return (
          <li key={p.slug} className="proj">
            <div className="proj-row">
              <Link href={`/home/${p.slug}`} className="rail-item" data-track="Open project" aria-current={open && !chat ? "page" : undefined}>
                <span className="rail-title">{p.title}{p.private && <span className="tag">private</span>}</span>
              </Link>
              <Link href={`/home/${p.slug}`} className="proj-new" data-track="New change in project" aria-label={`New change in ${p.title}`} title="New change"><Plus /></Link>
            </div>
            {(open || (p.chats?.length ?? 0) > 0) && (
              <ul className="rail-list chats">
                {open && p.flagsmith_url && (
                  <li>
                    <a href={p.flagsmith_url} target="_blank" rel="noreferrer" className="rail-item chat-item rail-results">
                      <span className="rail-title rail-flagsmith"><BrandMark source="flagsmith" size={14} />Flagsmith dashboard</span>
                    </a>
                  </li>
                )}
                {(p.chats ?? []).map((c) => (
                  <li key={c.id}>
                    <Link href={`/home/${p.slug}/${c.slug}`} className="rail-item chat-item" data-track="Open chat" aria-current={c.id === chat ? "page" : undefined}>
                      <span className="rail-title">{c.title}</span>
                      {STATUS[c.status] && <span className={`chat-status ${c.status}`}>{STATUS[c.status]}</span>}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function WorkspaceBrand({ folded = false, href = "/home" }: { folded?: boolean; href?: string }) {
  return (
    <Link href={href} className="wordmark twig-workspace-brand" aria-label="Twig home">
      <span aria-hidden="true">
        {!folded && "TW"}
        <span className="twig-feather" />
        {!folded && "G"}
      </span>
    </Link>
  );
}

type RailProps = {
  project?: string;
  chat?: string;
  initialProjects?: Project[];
  initialAccount?: { email?: string; whatsapp?: WhatsAppStatus };
};

/** `project` / `chat` (chat id) mark where we are. */
export function Rail({ project = "", chat = "", initialProjects, initialAccount }: RailProps) {
  const [projects, setProjects] = useState<Project[] | null | undefined>(initialProjects);
  const [email, setEmail] = useState(initialAccount?.email);
  const [gh, setGh] = useState<GitHubStatus | null>(null);
  const [wa, setWa] = useState(initialAccount?.whatsapp);
  const [folded, setFolded] = useState(false);
  const [open, setOpen] = useState(false);
  const githubLabel = gh?.connected ? `GitHub: @${gh.login}` : gh ? "Connect GitHub" : "Connections";

  const loadProjects = useCallback(() => {
    api<Project[]>("/api/projects").then(setProjects).catch(() => setProjects(current => current ?? null));
  }, []);

  useEffect(() => {
    loadProjects();
    if (!initialAccount?.email) api<Me>("/api/me").then(me => setEmail(me.email)).catch(() => {});
    api<GitHubStatus>("/api/github").then(setGh).catch(() => {});
    const loadWa = () => api<WhatsAppStatus>("/api/whatsapp").then(setWa).catch(() => {});
    loadWa();
    window.addEventListener("le:chats", loadProjects);
    window.addEventListener("le:whatsapp", loadWa); // /connect links or unlinks the number
    return () => {
      window.removeEventListener("le:chats", loadProjects);
      window.removeEventListener("le:whatsapp", loadWa);
    };
  }, [initialAccount?.email, loadProjects]);

  return (
    <>
      <aside className={`rail${folded ? " folded" : ""}`}>
        <button type="button" className="rail-fold" onClick={() => setFolded((f) => !f)} aria-label={folded ? "Open the sidebar" : "Fold the sidebar"} aria-expanded={!folded}>
          <ChevronLeft />
        </button>
        <WorkspaceBrand folded={folded} />
        <Link href="/new" className="rail-new" title={folded ? "New project" : undefined}>
          <Plus />
          {!folded && "New project"}
        </Link>
        {!folded && (
          <nav aria-label="Projects and chats" className="rail-scroll scroll-slim">
            <p className="label">Projects</p>
            <ProjectList projects={projects} project={project} chat={chat} />
          </nav>
        )}
        <div className="rail-foot">
          <Link href="/connect" className="rail-link rail-github" title={folded ? "Connections" : githubLabel}>
            {folded ? "⌁" : githubLabel}
          </Link>
          {!folded && wa?.configured && (
            <Link href="/connect" className="rail-link">{wa.connected ? `WhatsApp: ${wa.phone}` : "Connect WhatsApp"}</Link>
          )}
          {!folded && email && <span className="rail-who" title={email}>{email}</span>}
          <a href="/auth/logout" className="rail-link" title={folded ? "Sign out" : undefined}>
            {folded ? "↩" : "Sign out"}
          </a>
        </div>
      </aside>

      <header className="topbar">
        <WorkspaceBrand />
        <nav className="topbar-nav">
          <button type="button" className="rail-link" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
            Projects
          </button>
          <Link href="/new" className="rail-link">New</Link>
          <Link href="/connect" className="rail-link">Connections</Link>
        </nav>
        {open && (
          <div className="topbar-panel scroll-slim">
            <ProjectList projects={projects} project={project} chat={chat} />
            <div className="rail-foot">
              {email && <span className="rail-who" title={email}>{email}</span>}
              <a href="/auth/logout" className="rail-link">Sign out</a>
            </div>
          </div>
        )}
      </header>
    </>
  );
}
