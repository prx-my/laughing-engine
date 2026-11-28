"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type GitHubStatus, type Me, type Project } from "@/lib/api";
import { ChevronLeft, Plus } from "./icons";

// The left rail (after recruit): projects, a fold arrow on its edge, and who is signed in.
// Below 768px it is a slim top bar with the projects behind a toggle.
function ProjectList({ projects, current }: { projects: Project[]; current: string }) {
  if (!projects.length) return <p className="rail-who">No projects yet.</p>;
  return (
    <ul className="rail-list">
      {projects.map((p) => (
        <li key={p.slug}>
          <Link href={`/p/${p.slug}`} className="rail-item" aria-current={p.slug === current ? "page" : undefined}>
            <span className="rail-title">{p.title}{p.private && <span className="tag">private</span>}</span>
            <span className="rail-meta">{p.repo.replace(/^https:\/\/github\.com\//, "").replace(/\.git$/, "")}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function Rail({ current }: { current: string }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [me, setMe] = useState<Me | null>(null);
  const [gh, setGh] = useState<GitHubStatus | null>(null);
  const [folded, setFolded] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    api<Project[]>("/api/projects").then(setProjects).catch(() => {});
    api<Me>("/api/me").then(setMe).catch(() => {});
    api<GitHubStatus>("/api/github").then(setGh).catch(() => {});
  }, []);

  return (
    <>
      <aside className={`rail${folded ? " folded" : ""}`}>
        <button type="button" className="rail-fold" onClick={() => setFolded((f) => !f)} aria-label={folded ? "Open the sidebar" : "Fold the sidebar"} aria-expanded={!folded}>
          <ChevronLeft />
        </button>
        <span className="wordmark">{folded ? "le" : "laughing engine"}</span>
        <Link href="/new" className="rail-new" title={folded ? "New project" : undefined}>
          <Plus />
          {!folded && "New project"}
        </Link>
        {!folded && (
          <nav aria-label="Projects" className="rail-scroll scroll-slim">
            <p className="label">Projects</p>
            <ProjectList projects={projects} current={current} />
          </nav>
        )}
        <div className="rail-foot">
          <Link href="/connect" className="rail-link" title={folded ? "Connections" : undefined}>
            {folded ? "⌁" : gh?.connected ? `GitHub · @${gh.login}` : "Connect GitHub"}
          </Link>
          {!folded && me && <span className="rail-who" title={me.email}>{me.email}</span>}
          <a href="/auth/logout" className="rail-link" title={folded ? "Sign out" : undefined}>
            {folded ? "↩" : "Sign out"}
          </a>
        </div>
      </aside>

      <header className="topbar">
        <span className="wordmark">laughing engine</span>
        <nav className="topbar-nav">
          <button type="button" className="rail-link" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
            Projects
          </button>
          <Link href="/new" className="rail-link">New</Link>
          <Link href="/connect" className="rail-link">Connections</Link>
          <a href="/auth/logout" className="rail-link">Sign out</a>
        </nav>
        {open && (
          <div className="topbar-panel scroll-slim">
            <ProjectList projects={projects} current={current} />
          </div>
        )}
      </header>
    </>
  );
}
