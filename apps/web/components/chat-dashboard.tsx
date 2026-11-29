"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, type ActivityStatus, type TestRow } from "@/lib/api";
import { ActivityCard, BrandMark } from "./activity";
import { TestDetail } from "./results-dashboard";
import { ShareButton } from "./share";

// One chat's test, live from Flagsmith: /home/<project>/<chat>/dashboard. Public and read-only like every
// shared link; the numbers come from Flagsmith through the server (its keys never reach the browser).

type Dashboard = {
  project: { slug: string; title: string };
  test: TestRow | null;
  flagsmith: ActivityStatus | null;
  checked_at: number | null;
};

function ago(t: number | null): string | null {
  if (!t) return null;
  const m = Math.round((Date.now() / 1000 - t) / 60);
  return m < 1 ? "just now" : m === 1 ? "1 min ago" : m < 60 ? `${m} min ago` : `${Math.round(m / 60)} h ago`;
}

export function ChatDashboard({ chatId, project, chatSlug }: { chatId: string; project: string; chatSlug: string }) {
  const [data, setData] = useState<Dashboard | null>(null);
  const [failed, setFailed] = useState(false);
  const [, tick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const load = () =>
      api<Dashboard>(`/api/chats/${chatId}/dashboard`, { signal: controller.signal })
        .then((d) => { setData(d); setFailed(false); })
        .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    void load();
    // the server asks Flagsmith every 5 minutes and keeps the numbers; re-read often so they show at once
    const every = setInterval(() => { void load(); tick((n) => n + 1); }, 20_000);
    return () => { clearInterval(every); controller.abort(); };
  }, [chatId]);

  const t = data?.test;
  const fs = data?.flagsmith;
  const updated = ago(data?.checked_at ?? null);

  return (
    <main className="main report-main">
      <header className="pagebar report-pagebar no-print">
        <span className="report-project">{data?.project.title ?? " "}{t && <> <span aria-hidden>/</span> {t.title}</>}</span>
        <span className="pagebar-actions">
          <ShareButton />
          {fs?.dashboard_url && <a className="chip report-control" href={fs.dashboard_url} target="_blank" rel="noreferrer">Open in Flagsmith</a>}
        </span>
      </header>
      <div className="scroll">
        <div className="page dashboard">
          <header className="flagsmith-hero">
            <span className="flagsmith-hero-brand"><BrandMark source="flagsmith" size={40} /><span>Flagsmith</span></span>
            <h1 className="report-heading">Live test</h1>
            <p className="flagsmith-live">
              <span className={`activity-dot${t?.status === "running" ? " live" : ""}`} aria-hidden />
              {t?.status === "running" ? "Live from Flagsmith" : t?.status === "shipped" ? "Finished in Flagsmith" : "From Flagsmith"}
              {updated && <> · updated {updated}</>}
            </p>
          </header>

          {failed && !data && <p className="report-message report-glass" role="status">This dashboard couldn&apos;t load. Reload the page to try again.</p>}
          {!data && !failed && <div className="dash-skeleton report-glass" role="status"><span className="sr-only">Loading the test</span></div>}
          {data && !t && (
            <div className="dash-empty report-glass">
              <div>
                <h2>No test in this chat yet</h2>
                <p>When the chat sets up a test in Flagsmith, its numbers appear here, live.</p>
              </div>
              <Link className="btn" href={`/home/${project}/${chatSlug}`}>Open the chat</Link>
            </div>
          )}
          {fs && (fs.state === "working" || fs.state === "failed") && <ActivityCard status={fs} />}
          {t && <TestDetail t={t} project={project} onDashboard />}
        </div>
      </div>
    </main>
  );
}
