"use client";

import Link from "next/link";
import { type ReactNode, useEffect, useId, useState } from "react";
import { api, type MetricResult, type ProjectResults, type TestRow } from "@/lib/api";
import { PoweredBy } from "./activity";
import { ShareButton } from "./share";
import { IntervalPlot, type Interval, Sparkline, StackedArea, TimeLines } from "./charts";
import { Bars, RoundsBar } from "./test-cards";

// Each chart answers one question a person asks about a test:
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

// Each metric's verdict is Flagsmith's (the server's "reading", from the chance to win), never re-judged here.
const READING: Record<string, { verdict: Interval["verdict"]; goal: string; watch: string }> = {
  "clearly better": { verdict: "good", goal: "clearly better", watch: "fine" },
  "clearly worse": { verdict: "bad", goal: "clearly worse", watch: "got worse" },
  "no clear difference yet": { verdict: "neutral", goal: "not clear yet", watch: "holding steady" },
  "too early": { verdict: "neutral", goal: "too early", watch: "too early" },
};

function intervals(metrics: MetricResult[]): Interval[] {
  return metrics.map((m) => {
    const goal = m.role === "goal";
    const r = READING[m.reading ?? "too early"] ?? READING["too early"];
    return { name: goal ? `${m.label} (main goal)` : m.label, lift: m.lift, low: m.lift_low, high: m.lift_high,
             verdict: r.verdict, note: goal ? r.goal : r.watch };
  });
}

function WaitingChart({ chance, next }: { chance: number | null | undefined; next?: number }) {
  return (
    <div className="chart-waiting">
      {chance != null && <p className="waiting-big">{pct(chance)}</p>}
      <p className="small muted">The trend appears after two updates.{next ? ` Next update in about ${next} min.` : ""}</p>
    </div>
  );
}

// One chart with its title, a line on what it shows, and its own numbers one click away (and always on paper).
function ChartBlock({ title, note, table, children }: {
  title: string; note: string; table: ReactNode; children: ReactNode;
}) {
  const [numbers, setNumbers] = useState(false);
  const id = useId();
  return (
    <figure className="chart-block report-glass" aria-labelledby={id}>
      <figcaption className="chart-caption">
        <div>
          <h3 id={id}>{title}</h3>
          <p>{note}</p>
        </div>
        <button type="button" className="chip report-control no-print" onClick={() => setNumbers((n) => !n)}
          aria-expanded={numbers} aria-controls={`${id}-data`} aria-label={`${numbers ? "Hide data" : "Show data"} for ${title}`}>
          {numbers ? "Hide data" : "Show data"}
        </button>
      </figcaption>
      {children}
      <div id={`${id}-data`} className={numbers ? "chart-numbers" : "chart-numbers print-only"}>{table}</div>
    </figure>
  );
}

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div className="table-scroll" role="region" aria-label="Chart data" tabIndex={0}>
      <table className="results-table">
        <thead><tr>{head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => (j === 0 ? <th key={j} scope="row">{c}</th> : <td key={j}>{c}</td>))}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function TestDetail({ t, project, onDashboard = false }: { t: TestRow; project: string; onDashboard?: boolean }) {
  const r = t.results;
  const history = t.history ?? [];
  const times = history.map((h) => h.at);
  const goalMeta = t.metrics?.[0];
  const goalName = goalMeta?.label ?? t.goal ?? "The main goal";
  const fmtGoal = perVisitor(goalMeta);
  const enough = history.length >= 2;
  const simulated = Boolean(t.rounds?.total);
  const at = (s: string) => new Date(s).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

  return (
    <section className="test-detail" aria-labelledby="report-test-title">
      <header className="report-overview report-glass">
        <div className="test-head">
          <h2 id="report-test-title">{t.title}</h2>
          <span className={`badge${r ? ` b-${r.badge}` : ""}`}>{r ? BADGE[r.badge] : STATUS[t.status] ?? t.status}</span>
        </div>
        {r ? (
          <>
            <div className="report-summary">
              <div className="report-reading">
                <p className="test-verdict">{r.sentence}</p>
                {r.outlook?.text && <p className="muted">{r.outlook.text}</p>}
              </div>
              <dl className="report-facts">
                <div>
                  <dt>Chance the new version is better</dt>
                  <dd>{pct(r.chance_to_win)}</dd>
                </div>
                <div>
                  <dt>{simulated ? "Simulated visitors" : "Visitors in the test"}</dt>
                  <dd>{(r.now.visitors + r.new.visitors).toLocaleString()}</dd>
                </div>
              </dl>
            </div>
            {r.metrics?.map((m) => m.money && <p key={m.label} className="small muted">{m.label}: {m.money.text}.</p>)}
            {!r.split_ok && <p className="report-warning">The visitor split isn&apos;t even, so wait before deciding.</p>}
          </>
        ) : <p className="muted">Results will appear after the first update.</p>}
        {t.rounds && t.rounds.sent < t.rounds.total && <RoundsBar rounds={t.rounds} />}
        <div className="report-overview-foot">
          <div className="detail-links no-print">
            {!onDashboard && <Link href={`/home/${project}/${t.chat_slug}/dashboard`}>Live dashboard</Link>}
            <Link href={`/home/${project}/${t.chat_slug}`}>Open the chat</Link>
            {t.live_url && <a href={t.live_url} target="_blank" rel="noreferrer">Open the live version <span aria-hidden="true">↗</span><span className="sr-only"> (opens in a new tab)</span></a>}
          </div>
          {r?.as_of && <p className="small muted">Data updated <time dateTime={r.as_of}>{at(r.as_of)}</time></p>}
        </div>
      </header>

      <ChartBlock title="Is the new version winning?"
        note="The chance after each update, with reference lines at 95% and 5%."
        table={<Table head={["Update", "Chance the new version is better"]}
          rows={history.length ? history.map((h) => [at(h.at), pct(h.metrics[0]?.chance_to_win)]) : [["Now", pct(r?.chance_to_win)]]} />}>
        {enough ? (
          <TimeLines times={times} label={`Chance the new version is better: ${pct(history.at(-1)?.metrics[0]?.chance_to_win)}`}
            series={[{ name: "Chance", tone: "s2", values: history.map((h) => h.metrics[0]?.chance_to_win ?? null) }]}
            fmt={(v) => pct(v)} min={0} max={1} refs={[{ at: 0.95, label: "Clear winner" }, { at: 0.05, label: "Current is better" }]} />
        ) : (
          <WaitingChart chance={r?.chance_to_win} next={r?.next_update_minutes} />
        )}
      </ChartBlock>

      <ChartBlock title={`${goalName}, per visitor`} note="The main goal for each version, measured per visitor over time."
        table={<Table head={["Update", "Current", "New version"]}
          rows={history.length ? history.map((h) => [at(h.at), h.metrics[0]?.now == null ? "—" : fmtGoal(h.metrics[0].now),
            h.metrics[0]?.new == null ? "—" : fmtGoal(h.metrics[0].new)])
            : [["Now", r?.now?.rate == null ? "—" : fmtGoal(r.now.rate), r?.new?.rate == null ? "—" : fmtGoal(r.new.rate)]]} />}>
        {enough ? (
          <TimeLines times={times} fmt={fmtGoal} label={`${goalName} per visitor over time`}
            series={[
              { name: "Current", tone: "s1", values: history.map((h) => h.metrics[0]?.now ?? null) },
              { name: "New", tone: "s2", values: history.map((h) => h.metrics[0]?.new ?? null) },
            ]} />
        ) : r?.now && r?.new && r.now.visitors + r.new.visitors > 0 ? (
          <Bars now={r.now} next={r.new} />
        ) : (
          <p className="chart-empty">Fills in after the first update.</p>
        )}
      </ChartBlock>

      {r?.metrics && r.metrics.length > 0 && (
        <ChartBlock title={r.metrics.length > 1 ? "Did anything get worse?" : "How big is the change?"}
          note="The dot shows the estimated change. The line shows its likely range."
          table={<Table head={["What", "Current", "New version", "Change", "Likely range", "Chance better"]}
            rows={r.metrics.map((m) => {
              const f = perVisitor(m);
              return [`${m.label}${m.role === "goal" ? " (main goal)" : ""}`, m.now.per_visitor == null ? "—" : f(m.now.per_visitor),
                m.new.per_visitor == null ? "—" : f(m.new.per_visitor), signed(m.lift),
                m.lift_low == null ? "—" : `${signed(m.lift_low)} to ${signed(m.lift_high)}`, pct(m.chance_to_win)];
            })} />}>
          <IntervalPlot rows={intervals(r.metrics)} label="Change per metric with the new version" />
        </ChartBlock>
      )}

      <ChartBlock title="Were visitors split evenly?" note="The cumulative number of visitors who saw each version."
        table={<Table head={["Update", "Current", "New version"]}
          rows={history.length ? history.map((h) => [at(h.at), h.visitors_now.toLocaleString(), h.visitors_new.toLocaleString()]) : [["Now", r?.now?.visitors.toLocaleString() ?? "—", r?.new?.visitors.toLocaleString() ?? "—"]]} />}>
        {enough ? (
          <StackedArea times={times} now={history.map((h) => h.visitors_now)} next={history.map((h) => h.visitors_new)}
            label={`Visitors: current ${history.at(-1)?.visitors_now}, new ${history.at(-1)?.visitors_new}`} />
        ) : (
          <p className="chart-empty">{r ? `${r.now.visitors} saw the current version, ${r.new.visitors} the new one.` : "Fills in after the first update."}</p>
        )}
      </ChartBlock>
    </section>
  );
}

export function ResultsDashboard({ project, title }: { project: string; title: string }) {
  const [data, setData] = useState<ProjectResults | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [pick, setPick] = useState<string | null>(null);
  const [exportedAt, setExportedAt] = useState("");

  useEffect(() => {
    const stamp = () => setExportedAt(new Date().toLocaleString());
    stamp();
    window.addEventListener("beforeprint", stamp);
    return () => window.removeEventListener("beforeprint", stamp);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let loading = false;
    const load = async () => {
      if (loading) return;
      loading = true;
      try {
        const results = await api<ProjectResults>(`/api/projects/${project}/results`, { signal: controller.signal });
        if (!controller.signal.aborted) {
          setData(results);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally {
        loading = false;
      }
    };
    void load();
    const every = setInterval(() => void load(), 30_000); // the server refreshes from Flagsmith; we just re-read
    return () => {
      clearInterval(every);
      controller.abort();
    };
  }, [project, retry]);

  const tests = data?.tests ?? [];
  const chosen = tests.find((t) => t.chat_id === pick) ?? tests.find((t) => t.status === "running") ?? tests[0];

  return (
    <main className="main report-main">
      <header className="pagebar report-pagebar no-print">
        <span className="report-project">{title}</span>
        <span className="pagebar-actions">
          <ShareButton />
          <button type="button" className="chip report-control report-export" onClick={() => window.print()} disabled={!data?.has_data}>Export to PDF</button>
        </span>
      </header>
      <div className="scroll">
        <div className="page dashboard">
          <header>
            <h1 className="report-heading">Results</h1>
            <PoweredBy source="flagsmith" />
            {data && <p className="print-only small muted">{title} · Exported {exportedAt}</p>}
          </header>
          {failed && (
            <div className="report-message report-glass no-print">
              <p role="status">{data ? "Couldn’t refresh results. The last available data is shown below." : "Couldn’t load the results."}</p>
              <button type="button" className="chip report-control" onClick={() => {
                setFailed(false);
                setRetry((n) => n + 1);
              }}>Try again</button>
            </div>
          )}
          {!data && !failed && <div className="dash-skeleton report-glass" role="status"><span className="sr-only">Loading results</span></div>}
          {data && tests.length === 0 && (
            <div className="dash-empty report-glass">
              <div>
                <h2>No tests yet</h2>
                <p>Start a chat and ask for a test, for example “test a shorter signup form”.</p>
              </div>
              <Link className="btn" href={`/home/${project}`}>Start a change</Link>
            </div>
          )}
          {tests.length > 0 && (
            <>
              <ul className="test-list no-print" aria-label="Tests in this project">
                {tests.map((t) => {
                  const r = t.results;
                  const visitors = (r?.now?.visitors ?? 0) + (r?.new?.visitors ?? 0);
                  const on = t.chat_id === chosen?.chat_id;
                  return (
                    <li key={t.chat_id}>
                      <button type="button" className={`test-item${on ? " on" : ""}`} onClick={() => setPick(t.chat_id)} aria-pressed={on}>
                        <span className="test-name">{t.title}</span>
                        <span className="test-meta">{STATUS[t.status] ?? t.status}{visitors ? `, ${visitors.toLocaleString()} ${t.rounds?.total ? "simulated " : ""}visitors` : ""}</span>
                        {!!t.history?.length && <Sparkline values={t.history.map((h) => h.metrics[0]?.chance_to_win ?? null)} label={`Chance over time for ${t.title}`} />}
                        {r && <span className={`badge b-${r.badge}`}>{BADGE[r.badge]}</span>}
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
