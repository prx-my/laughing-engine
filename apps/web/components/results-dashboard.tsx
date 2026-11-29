"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api, type MetricResult, type ProjectResults, type TestRow } from "@/lib/api";
import { IntervalPlot, type Interval, Sparkline, StackedArea, TimeLines } from "./charts";
import { Bars, RoundsBar } from "./test-cards";

// A project's results, charts first. Each chart answers one question a person asks about a test:
// is the new version winning, how is the main goal moving, did anything get worse, were visitors
// split evenly. Numbers are one toggle away; Export to PDF is the browser's print, styled for paper.
// The charts draw the server's snapshots (one per Flagsmith recalculation, every 5 minutes).

const pct = (x: number | null | undefined, digits = 0) => (x == null ? "—" : `${(x * 100).toFixed(digits)}%`);
const signed = (x: number | null | undefined) => (x == null ? "—" : `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(0)}%`);
const STATUS: Record<string, string> = { ready: "Not started", running: "Running", shipped: "Finished" };
const BADGE: Record<string, string> = {
  collecting: "Collecting", winner: "Clear winner", loser: "Current is better", leaning: "Leaning new",
  "leaning-current": "Leaning current", tied: "Too close to call", untrusted: "Don't trust yet", careful: "Ahead, with a catch",
};

function perVisitor(m: { kind?: string } | undefined) {
  return (v: number) => (m?.kind === "occurrence" || !m?.kind ? pct(v, 1) : v.toLocaleString(undefined, { maximumFractionDigits: 2 }));
}

function intervals(metrics: MetricResult[]): Interval[] {
  return metrics.map((m) => {
    const goal = m.role === "goal";
    const sure = m.lift_low != null && m.lift_high != null && (m.lift_low > 0 || m.lift_high < 0);
    const up = (m.lift ?? 0) > 0;
    const good = m.better === "less" ? !up : up;
    const verdict: Interval["verdict"] = !sure ? "neutral" : good ? "good" : "bad";
    const note = !sure ? (goal ? "not clear yet" : "holding steady") : good ? (goal ? "better" : "fine") : "worse";
    return { name: goal ? `${m.label} (main goal)` : m.label, lift: m.lift, low: m.lift_low, high: m.lift_high, verdict, note };
  });
}

function WaitingChart({ big, note, next }: { big: string; note: string; next?: number }) {
  return (
    <div className="chart-waiting">
      <p className="waiting-big">{big}</p>
      <p className="small muted">{note}. The chart over time draws itself from the next update{next ? `, in about ${next} min` : ""}.</p>
    </div>
  );
}

function NumbersTable({ t }: { t: TestRow }) {
  const r = t.results!;
  return (
    <div className="table-scroll scroll-slim">
      <table className="results-table">
        <thead>
          <tr><th scope="col">What</th><th scope="col">Current</th><th scope="col">New version</th><th scope="col">Change</th><th scope="col">Likely range</th><th scope="col">Chance better</th></tr>
        </thead>
        <tbody>
          <tr><th scope="row">Visitors</th><td>{r.now.visitors}</td><td>{r.new.visitors}</td><td colSpan={3} /></tr>
          {(r.metrics ?? []).map((m) => {
            const f = perVisitor(m);
            return (
              <tr key={m.label}>
                <th scope="row">{m.label}{m.role === "goal" ? " (main goal)" : ""}</th>
                <td>{m.now.per_visitor == null ? "—" : f(m.now.per_visitor)}</td>
                <td>{m.new.per_visitor == null ? "—" : f(m.new.per_visitor)}</td>
                <td>{signed(m.lift)}</td>
                <td>{m.lift_low == null ? "—" : `${signed(m.lift_low)} to ${signed(m.lift_high)}`}</td>
                <td>{pct(m.chance_to_win)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function TestDetail({ t, project }: { t: TestRow; project: string }) {
  const [numbers, setNumbers] = useState(false);
  const r = t.results;
  const history = t.history ?? [];
  const times = history.map((h) => h.at);
  const goalMeta = t.metrics?.[0];
  const goalName = goalMeta?.label ?? t.goal ?? "The main goal";
  const fmtGoal = perVisitor(goalMeta);
  const enough = history.length >= 2;

  return (
    <section className="test-detail" aria-label={`Test: ${t.title}`}>
      <header className="test-head">
        <div>
          <h2>{t.title}</h2>
          {r && <p className="test-verdict">{r.sentence}</p>}
        </div>
        {r && <span className={`badge b-${r.badge}`}>{BADGE[r.badge]}</span>}
      </header>
      {t.rounds && t.rounds.sent < t.rounds.total && <RoundsBar rounds={t.rounds} />}

      <figure className="chart-block">
        <figcaption>
          <strong>Is the new version winning?</strong>
          <span>The chance the new version is better, after each update. Above the top line it&apos;s a clear winner.</span>
        </figcaption>
        {enough ? (
          <TimeLines times={times} label={`Chance the new version is better: ${pct(history.at(-1)?.metrics[0]?.chance_to_win)}`}
            series={[{ name: "Chance", tone: "s2", values: history.map((h) => h.metrics[0]?.chance_to_win ?? null) }]}
            fmt={(v) => pct(v)} min={0} max={1} refs={[{ at: 0.95, label: "Clear winner" }, { at: 0.05, label: "Current better" }]} />
        ) : (
          <WaitingChart big={pct(r?.chance_to_win)} note="Chance the new version is better" next={r?.next_update_minutes} />
        )}
      </figure>

      <div className="chart-pair">
        <figure className="chart-block">
          <figcaption>
            <strong>{goalName}, per visitor</strong>
            <span>Each version over time.</span>
          </figcaption>
          {enough ? (
            <TimeLines times={times} fmt={fmtGoal} height={200} label={`${goalName} per visitor over time`}
              series={[
                { name: "Current", tone: "s1", values: history.map((h) => h.metrics[0]?.now ?? null) },
                { name: "New", tone: "s2", values: history.map((h) => h.metrics[0]?.new ?? null) },
              ]} />
          ) : r?.now && r?.new && r.now.visitors + r.new.visitors > 0 ? (
            <Bars now={r.now} next={r.new} />
          ) : (
            <p className="chart-empty">Fills in after the first update.</p>
          )}
        </figure>
        <figure className="chart-block">
          <figcaption>
            <strong>Were visitors split evenly?</strong>
            <span>Visitors who saw each version, adding up.</span>
          </figcaption>
          {enough ? (
            <StackedArea times={times} now={history.map((h) => h.visitors_now)} next={history.map((h) => h.visitors_new)}
              label={`Visitors: current ${history.at(-1)?.visitors_now}, new ${history.at(-1)?.visitors_new}`} />
          ) : (
            <p className="chart-empty">{r ? `${r.now.visitors} saw the current version, ${r.new.visitors} the new one.` : "Fills in after the first update."}</p>
          )}
          {r && !r.split_ok && <p className="small warn">The split isn&apos;t even, so wait before deciding.</p>}
        </figure>
      </div>

      {r?.metrics && r.metrics.length > 0 && (
        <figure className="chart-block">
          <figcaption>
            <strong>{r.metrics.length > 1 ? "Did anything get worse?" : "How big is the change?"}</strong>
            <span>The change with the new version. The bar is where the real change most likely sits; if it crosses the middle line, it isn&apos;t clear yet.</span>
          </figcaption>
          <IntervalPlot rows={intervals(r.metrics)} label="Change per metric with the new version" />
        </figure>
      )}

      <div className="detail-foot no-print">
        <Link href={`/p/${project}/${t.chat_slug}`}>Open the chat</Link>
        {t.live_url && <a href={t.live_url} target="_blank" rel="noreferrer">Open the live version</a>}
        {r && (
          <button type="button" className="chip" onClick={() => setNumbers((n) => !n)} aria-expanded={numbers}>
            {numbers ? "Hide the numbers" : "Show the numbers"}
          </button>
        )}
      </div>
      {r && <div className={numbers ? undefined : "print-only"}><NumbersTable t={t} /></div>}
    </section>
  );
}

export function ResultsDashboard({ project, title }: { project: string; title: string }) {
  const [data, setData] = useState<ProjectResults | null>(null);
  const [failed, setFailed] = useState("");
  const [pick, setPick] = useState<string | null>(null);
  const [exportedAt, setExportedAt] = useState("");

  useEffect(() => {
    const stamp = () => setExportedAt(new Date().toLocaleString());
    stamp();
    window.addEventListener("beforeprint", stamp);
    return () => window.removeEventListener("beforeprint", stamp);
  }, []);

  useEffect(() => {
    const load = () => api<ProjectResults>(`/api/projects/${project}/results`).then(setData).catch((e) => setFailed(String(e.message ?? e)));
    void load();
    const every = setInterval(load, 30_000); // the server refreshes from Flagsmith; we just re-read
    return () => clearInterval(every);
  }, [project]);

  const tests = useMemo(() => data?.tests ?? [], [data]);
  const chosen = tests.find((t) => t.chat_id === pick) ?? tests.find((t) => t.status === "running") ?? tests[0];

  return (
    <main className="main">
      <div className="pagebar">
        <span className="muted">{title} / Results</span>
        <button type="button" className="chip no-print" onClick={() => window.print()} disabled={!data?.has_data}>Export to PDF</button>
      </div>
      <div className="scroll scroll-slim">
        <div className="page dashboard">
          <h1 className="greeting">Results</h1>
          {data && <p className="print-only small muted">{title}, exported {exportedAt}</p>}
          {failed && <p className="notice">The results didn&apos;t load: {failed}. Reload the page to try again.</p>}
          {!data && !failed && <div className="dash-skeleton" aria-busy="true" aria-label="Loading the results" />}
          {data && tests.length === 0 && (
            <div className="dash-empty">
              <p>No tests in this project yet. Ask for one in a chat, for example “test a shorter signup form”, and its results appear here.</p>
              <Link className="btn" href={`/p/${project}`}>Start a change</Link>
            </div>
          )}
          {tests.length > 0 && (
            <>
              <ul className="test-list" aria-label="Tests in this project">
                {tests.map((t) => {
                  const r = t.results;
                  const visitors = (r?.now?.visitors ?? 0) + (r?.new?.visitors ?? 0);
                  const on = t.chat_id === chosen?.chat_id;
                  return (
                    <li key={t.chat_id}>
                      <button type="button" className={`test-item${on ? " on" : ""}`} onClick={() => setPick(t.chat_id)} aria-pressed={on}>
                        <span className="test-name">{t.title}</span>
                        <span className="test-meta">{STATUS[t.status] ?? t.status}{visitors ? `, ${visitors.toLocaleString()} visitors` : ""}</span>
                        <Sparkline values={(t.history ?? []).map((h) => h.metrics[0]?.chance_to_win ?? null)} label={`Chance over time for ${t.title}`} />
                        {r ? <span className={`badge b-${r.badge}`}>{BADGE[r.badge]}</span> : <span className="badge">Not started</span>}
                      </button>
                    </li>
                  );
                })}
              </ul>
              {chosen && <TestDetail key={chosen.chat_id} t={chosen} project={project} />}
            </>
          )}
        </div>
      </div>
    </main>
  );
}
