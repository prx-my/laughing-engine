"use client";

import Link from "next/link";
import { useState } from "react";
import type { PublicProject } from "@/lib/api";

// Sharing: every project, chat and results page has a plain link that anyone can open, signed in or
// not, and it never expires. Only a chat's owner can write in it; everyone else reads.

/** Copies this page's address. */
export function ShareButton({ href }: { href?: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    const url = href ? new URL(href, window.location.origin).href : window.location.href;
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      window.prompt("Copy this link", url); // clipboard blocked: let the person copy it by hand
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }
  return (
    <button type="button" className="chip share-button" onClick={() => void copy()} aria-live="polite">
      {copied ? "Link copied" : "Share"}
    </button>
  );
}

const STATUS: Record<string, string> = { previewing: "preview ready", published: "live", merged: "on the real site" };

/** The left column for someone without an account: this project's chats and results, and a way to sign in. */
export function VisitorRail({ project, chat = "", results = false }: { project: PublicProject; chat?: string; results?: boolean }) {
  return (
    <aside className="rail visitor-rail" aria-label="Shared project">
      <Link href="/" className="visitor-brand">Twig</Link>
      <ul className="rail-list">
        <li>
          <Link href={`/home/${project.slug}`} className="rail-item" aria-current={!chat && !results ? "page" : undefined}>
            <span className="rail-title">{project.title}</span>
          </Link>
          <ul className="rail-list chats">
            <li>
              <Link href={`/home/${project.slug}/results`} className="rail-item chat-item" aria-current={results ? "page" : undefined}>
                <span className="rail-title">Results</span>
              </Link>
            </li>
            {project.chats.map((c) => (
              <li key={c.id}>
                <Link href={`/home/${project.slug}/${c.slug}`} className="rail-item chat-item" aria-current={c.id === chat ? "page" : undefined}>
                  <span className="rail-title">{c.title}</span>
                  {STATUS[c.status] && <span className={`chat-status ${c.status}`}>{STATUS[c.status]}</span>}
                </Link>
              </li>
            ))}
          </ul>
        </li>
      </ul>
      <a className="btn visitor-signin" href="/login">Sign in to make your own</a>
    </aside>
  );
}

/** A project as a shared link shows it to someone who can't start changes in it. */
export function SharedProject({ project }: { project: PublicProject }) {
  return (
    <main className="main">
      <div className="pagebar">
        <span className="muted crumbs">{project.title}</span>
        <ShareButton />
      </div>
      <div className="scroll scroll-slim">
        <div className="page">
          <h1 className="greeting">{project.title}</h1>
          <p className="muted">A shared project. Open a change to see the conversation, previews and test, or the results of every test.</p>
          <p><Link className="btn" href={`/home/${project.slug}/results`}>See the results</Link></p>
          {project.chats.length === 0 ? (
            <p className="muted">No changes in this project yet.</p>
          ) : (
            <ul className="shared-chats">
              {project.chats.map((c) => (
                <li key={c.id}>
                  <Link href={`/home/${project.slug}/${c.slug}`}>{c.title}</Link>
                  {STATUS[c.status] && <span className={`chat-status ${c.status}`}>{STATUS[c.status]}</span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </main>
  );
}
