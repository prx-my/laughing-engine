"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api, type ProjectResults, type TestRow } from "@/lib/api";
import { Bars } from "./test-cards";

// A project's results: every test in one table, the chosen test's success rate over time, and
// Export to PDF (the browser's print, styled for paper). Greyed out until a test has numbers.
// Two series everywhere, as on the chat cards: Current (--s1) and New version (--s2).

const pct = (x: number | null | undefined, digits = 0) => (x == null ? "—" : `${(x * 100).toFixed(digits)}%`);
const signed = (x: number | null | undefined) => (x == null ? "—" : `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(0)}%`);
const STATUS: Record<string, string> = { ready: "Not started", running: "Running", shipped: "Finished" };
const BADGE: Record<string, string> = {
  collecting: "Collecting", winner: "Clear winner", loser: "Current is better", leaning: "Leaning new",
  "leaning-current": "Leaning current", tied: "Too close to call", untrusted: "Don't trust yet",
};

type Point = { at: string; now: number | null; new: number | null };

/** Per-bucket visitors and successes → the running success rate of each version. */
function rateOverTime(t: TestRow): Point[] {
  const conv = t.results?.conversions_over_time ?? [];
  const vis = t.results?.visitors_over_time ?? [];
  const byAt = new Map<string, { vn: number; vw: number; cn: number; cw: number }>();
  for (const v of vis) byAt.set(v.at, { vn: v.now, vw: v.new, cn: 0, cw: 0 });
  for (const c of conv) {
    const row = byAt.get(c.at) ?? { vn: 0, vw: 0, cn: 0, cw: 0 };
    row.cn = c.now;
    row.cw = c.new;
    byAt.set(c.at, row);
  }
  let vn = 0, vw = 0, cn = 0, cw = 0;
  return [...byAt.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([at, r]) => {
    vn += r.vn; vw += r.vw; cn += r.cn; cw += r.cw;
    return { at, now: vn ? cn / vn : null, new: vw ? cw / vw : null };
  });
}

const when = (at: string) => {
  const d = new Date(at);
  return Number.isNaN(d.getTime()) ? at : d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
};

function RateChart({ points, event }: { points: Point[]; event: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const W = 640, H = 240, L = 44, R = 96, T = 12, B = 28;
  const max = Math.max(0.01, ...points.flatMap((p) => [p.now ?? 0, p.new ?? 0])) * 1.15;
  const x = (i: number) => L + (points.length < 2 ? (W - L - R) / 2 : (i / (points.length - 1)) * (W - L - R));
  const y = (v: number) => T + (1 - v / max) * (H - T - B);
  const path = (key: "now" | "new") =>
    points.map((p, i) => (p[key] == null ? "" : `${i === 0 || points[i - 1][key] == null ? "M" : "L"}${x(i).toFixed(1)},${y(p[key]!).toFixed(1)}`)).join("");
  const ticks = [0, max / 2, max].map((v) => Math.round(v * 1000) / 1000);
  const last = points[points.length - 1];

  if (points.length === 0) return <p className="small muted">The chart fills in as Flagsmith counts visitors.</p>;

  return (
    <div className="rate-chart">
      <div className="results-head">
        <p className="small muted">Success rate over time: share of visitors with “{event}”, counted from the start of the test</p>
        <button type="button" className="chip no-print" onClick={() => setTable((t) => !t)} aria-pressed={table}>
          {table ? "Show chart" : "Show table"}
        </button>
      </div>
      <ul className="legend" aria-label="Legend">
        <li><span className="swatch s1" />Current</li>
        <li><span className="swatch s2" />New version</li>
      </ul>
      {table ? (
        <table className="results-table">
          <thead><tr><th scope="col">When</th><th scope="col">Current</th><th scope="col">New version</th></tr></thead>
          <tbody>
            {points.map((p) => <tr key={p.at}><th scope="row">{when(p.at)}</th><td>{pct(p.now, 1)}</td><td>{pct(p.new, 1)}</td></tr>)}
          </tbody>
        </table>
      ) : (
        <div className="chart-wrap">
          <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Success rate over time. Latest: current ${pct(last.now, 1)}, new version ${pct(last.new, 1)}`}
            onMouseLeave={() => setHover(null)}
            onMouseMove={(e) => {
              const box = e.currentTarget.getBoundingClientRect();
              const px = ((e.clientX - box.left) / box.width) * W;
              let best = 0;
              points.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i; });
              setHover(best);
            }}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="grid" />
                <text x={L - 6} y={y(t) + 4} className="axis" textAnchor="end">{pct(t)}</text>
              </g>
            ))}
            <text x={L} y={H - 8} className="axis">{when(points[0].at)}</text>
            {points.length > 1 && <text x={W - R} y={H - 8} className="axis" textAnchor="end">{when(last.at)}</text>}
            <path d={path("now")} className="line s1" />
            <path d={path("new")} className="line s2" />
            {points.length === 1 && (["now", "new"] as const).map((k) => last[k] != null && (
              <circle key={k} cx={x(0)} cy={y(last[k]!)} r={4} className={`dot ${k === "now" ? "s1" : "s2"}`} />
            ))}
            {/* direct labels at the line ends, so identity never rests on colour alone */}
            {last.now != null && <text x={W - R + 8} y={y(last.now) + 4} className="end-label">Current {pct(last.now, 1)}</text>}
            {last.new != null && <text x={W - R + 8} y={y(last.new) + (Math.abs(y(last.new) - y(last.now ?? -1)) < 14 ? 18 : 4)} className="end-label">New {pct(last.new, 1)}</text>}
            {hover != null && (
              <g>
                <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="crosshair" />
                {(["now", "new"] as const).map((k) => points[hover][k] != null && (
                  <circle key={k} cx={x(hover)} cy={y(points[hover][k]!)} r={4} className={`dot ${k === "now" ? "s1" : "s2"}`} />
                ))}
              </g>
            )}
          </svg>
          {hover != null && (
            <div className="chart-tip" style={{ left: `${(x(hover) / W) * 100}%` }} role="status">
              <strong>{when(points[hover].at)}</strong>
              <span><span className="swatch s1" />Current {pct(points[hover].now, 1)}</span>
              <span><span className="swatch s2" />New version {pct(points[hover].new, 1)}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function ResultsDashboard({ project, title }: { project: string; title: string }) {
  const [data, setData] = useState<ProjectResults | null>(null);
  const [exportedAt, setExportedAt] = useState("");
  useEffect(() => {
    const stamp = () => setExportedAt(new Date().toLocaleString());
    stamp();
    window.addEventListener("beforeprint", stamp);
    return () => window.removeEventListener("beforeprint", stamp);
  }, []);
  const [failed, setFailed] = useState("");
  const [pick, setPick] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api<ProjectResults>(`/api/projects/${project}/results`).then(setData).catch((e) => setFailed(String(e.message ?? e)));
    void load();
    const every = setInterval(load, 60_000); // the server refreshes from Flagsmith; we just re-read
    return () => clearInterval(every);
  }, [project]);

  const tests = useMemo(() => data?.tests ?? [], [data]);
  const chosen = tests.find((t) => t.chat_id === pick) ?? tests.find((t) => t.results?.now?.visitors) ?? tests[0];
  const totals = useMemo(() => ({
    running: tests.filter((t) => t.status === "running").length,
    finished: tests.filter((t) => t.status === "shipped").length,
    visitors: tests.reduce((n, t) => n + (t.results?.now?.visitors ?? 0) + (t.results?.new?.visitors ?? 0), 0),
  }), [tests]);
  const empty = !!data && !data.has_data;

  return (
    <main className="main">
      <div className="pagebar">
        <span className="muted">{title} · Results</span>
        <button type="button" className="btn no-print" onClick={() => window.print()} disabled={empty || !data}>Export to PDF</button>
      </div>
      <div className="scroll scroll-slim">
        <div className="page dashboard">
          <h1 className="greeting">Results</h1>
          {/* the export time is the browser's: render it only there, after the data, so server and browser HTML match */}
          {data && <p className="print-only small muted">{title} · exported {exportedAt}</p>}
          {failed && <p className="notice">Couldn&apos;t load the results: {failed}</p>}
          {!data && !failed && <p className="thinking">Loading the tests</p>}
          {empty && (
            <p className="dash-empty">
              {tests.length
                ? "Your tests haven't counted any visitors yet. This page fills in as soon as Flagsmith has numbers."
                : <>No tests in this project yet. Ask for a test in a chat, for example “test a shorter signup form”. <Link href={`/p/${project}`}>Start a change</Link></>}
            </p>
          )}
          {data && (
            <div className={empty ? "greyed" : undefined} aria-disabled={empty || undefined}>
              <dl className="tiles">
                <div><dt>Tests</dt><dd>{tests.length}</dd></div>
                <div><dt>Running now</dt><dd>{totals.running}</dd></div>
                <div><dt>Finished</dt><dd>{totals.finished}</dd></div>
                <div><dt>Visitors counted</dt><dd>{totals.visitors.toLocaleString()}</dd></div>
              </dl>

              <div className="table-scroll scroll-slim"><table className="results-table tests-table">
                <thead>
                  <tr>
                    <th scope="col">Test</th><th scope="col">Status</th><th scope="col">Visitors</th>
                    <th scope="col">Current</th><th scope="col">New version</th><th scope="col">Chance new is better</th>
                    <th scope="col">Change</th><th scope="col">Verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {(tests.length ? tests : [null]).map((t) => t ? (
                    <tr key={t.chat_id} className={t.chat_id === chosen?.chat_id ? "picked" : undefined}
                      onClick={() => setPick(t.chat_id)} style={{ cursor: "pointer" }}>
                      <th scope="row"><Link href={`/p/${project}/${t.chat_slug}`} onClick={(e) => e.stopPropagation()}>{t.title}</Link></th>
                      <td>{STATUS[t.status] ?? t.status}</td>
                      <td>{((t.results?.now?.visitors ?? 0) + (t.results?.new?.visitors ?? 0)).toLocaleString()}</td>
                      <td>{pct(t.results?.now?.rate, 1)}</td>
                      <td>{pct(t.results?.new?.rate, 1)}</td>
                      <td>{pct(t.results?.chance_to_win)}</td>
                      <td>{signed(t.results?.lift)}</td>
                      <td>{t.results ? <span className={`badge b-${t.results.badge}`}>{BADGE[t.results.badge]}</span> : "—"}</td>
                    </tr>
                  ) : (
                    <tr key="none"><th scope="row">—</th><td>—</td><td>0</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td></tr>
                  ))}
                </tbody>
              </table></div>

              {chosen && (
                <section className="card test results" aria-label={`Test: ${chosen.title}`}>
                  <div className="results-head">
                    <p className="label">{chosen.title}</p>
                    {chosen.results && <span className={`badge b-${chosen.results.badge}`}>{BADGE[chosen.results.badge]}</span>}
                  </div>
                  {chosen.results && <p className="results-sentence">{chosen.results.sentence}</p>}
                  {rateOverTime(chosen).length >= 2 ? (
                    <RateChart points={rateOverTime(chosen)} event={chosen.goal ?? "success"} />
                  ) : chosen.results?.now && chosen.results?.new && chosen.results.now.visitors + chosen.results.new.visitors > 0 ? (
                    // one moment in time: compare the two rates; the line over time appears once there are two
                    <div className="rate-chart">
                      <p className="small muted">Success rate: share of visitors with “{chosen.goal ?? "success"}”</p>
                      <Bars now={chosen.results.now} next={chosen.results.new} />
                      <p className="small muted">The chart over time appears once visitors arrive at different times.</p>
                    </div>
                  ) : (
                    <p className="small muted">The chart fills in as Flagsmith counts visitors.</p>
                  )}
                  <p className="small muted no-print">
                    <Link href={`/p/${project}/${chosen.chat_slug}`}>Open the chat</Link>
                    {chosen.live_url && <> · <a href={chosen.live_url} target="_blank" rel="noreferrer">Live link</a></>}
                    {chosen.results?.as_of && <> · Numbers from {when(chosen.results.as_of)}</>}
                  </p>
                </section>
              )}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
