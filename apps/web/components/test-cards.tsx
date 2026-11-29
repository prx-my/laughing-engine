"use client";

import type { Card, MetricName, MetricResult, Rounds, Side } from "@/lib/api";

// Cards for the agent's Flagsmith tools. Two series everywhere: Current (slot 1, blue) and
// New version (slot 2, orange) — validated with the dataviz skill's checker on the white page.
// Identity never rests on colour alone: every bar is labelled and the numbers are also a table.

type Of<K extends Card["kind"]> = Extract<Card, { kind: K }>;

const pct = (x: number | null | undefined, digits = 0) => (x == null ? "—" : `${(x * 100).toFixed(digits)}%`);
const signed = (x: number | null | undefined) => (x == null ? "—" : `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(0)}%`);

function Pending({ text }: { text: string }) {
  return <div className="card"><p className="thinking">{text}</p></div>;
}

function Failed({ text }: { text: string }) {
  return <div className="card card-error"><p className="small">{text}</p></div>;
}

export function Experiment({ card }: { card: Of<"experiment"> }) {
  if (card.status === "running" || card.status === "pending") return <Pending text="Setting up the test in Flagsmith" />;
  if (card.error) return <Failed text={`Couldn't set up the test: ${card.error}`} />;
  return (
    <div className="card test">
      <p className="label">{card.state === "running" ? "Test running" : "Test ready"}</p>
      <p>
        {card.state === "running"
          ? "Half of your visitors now see the new version; the other half keep the current one."
          : "Both versions are in place. Nothing changes for visitors until the test starts."}
      </p>
      <Counting metrics={card.metrics} goal={card.goal} />
    </div>
  );
}

// What the test counts: the main goal, then the watch-outs, in the person's own words.
function Counting({ metrics, goal }: { metrics?: MetricName[]; goal?: string }) {
  const main = metrics?.find((m) => m.role === "goal")?.label ?? goal;
  const watch = (metrics ?? []).filter((m) => m.role === "watch").map((m) => m.label);
  if (!main) return null;
  return (
    <dl className="counting">
      <div><dt>Main goal</dt><dd>{main}</dd></div>
      {watch.length > 0 && <div><dt>Keeping an eye on</dt><dd>{watch.join(", ")}</dd></div>}
    </dl>
  );
}

// Visitors arrive in rounds, like real traffic; say plainly what's in and when the rest lands.
export function Visitors({ card }: { card: Of<"visitors"> }) {
  if (card.status === "running" || card.status === "pending") return <Pending text="Sending the first visitors" />;
  if (card.error) return <Failed text={`Couldn't send visitors: ${card.error}`} />;
  const inRounds = (card.rounds ?? 1) > 1;
  return (
    <div className="card test">
      <p className="label">{card.simulated ? "Pretend visitors" : "Visitors"}</p>
      <p>
        {inRounds
          ? `The first ${card.sent} visitors are in. The rest of the ${card.planned} arrive over the next ${card.minutes_left} minutes, a few at a time, like real traffic.`
          : `${card.sent} visitors went through: ${card.now?.visitors ?? 0} saw the current version, ${card.new?.visitors ?? 0} saw the new one.`}
      </p>
      {inRounds && <RoundsBar rounds={{ sent: card.round ?? 1, total: card.rounds ?? 1, next_in_minutes: null }} />}
      {inRounds && <p className="small muted">The numbers fill in on their own, here and on the Results page. You can close this and come back.</p>}
    </div>
  );
}

export function RoundsBar({ rounds }: { rounds: Rounds }) {
  return (
    <div className="rounds" role="progressbar" aria-valuemin={0} aria-valuemax={rounds.total} aria-valuenow={rounds.sent}
      aria-label={`${rounds.sent} of ${rounds.total} rounds of visitors in`}>
      {Array.from({ length: rounds.total }, (_, i) => <span key={i} className={i < rounds.sent ? "in" : ""} />)}
      <span className="rounds-note">
        {rounds.sent >= rounds.total ? "All visitors are in" : `${rounds.sent} of ${rounds.total} rounds in${rounds.next_in_minutes ? `, next in about ${rounds.next_in_minutes} min` : ""}`}
      </span>
    </div>
  );
}

const BADGE: Record<string, string> = {
  collecting: "Collecting", winner: "Clear winner", loser: "Current is better", leaning: "Leaning new",
  "leaning-current": "Leaning current", tied: "Too close to call", untrusted: "Don't trust yet", careful: "Ahead, with a catch",
};

const WATCH: Record<string, string> = { fine: "Holding steady", worse: "Got worse", collecting: "Still counting" };

// A watch-out: did it hold steady with the new version?
function WatchRow({ m }: { m: MetricResult }) {
  const per = (x: number | null) => (x == null ? "—" : m.kind === "occurrence" ? pct(x, 1) : x.toLocaleString(undefined, { maximumFractionDigits: 2 }));
  return (
    <li className={`watch ${m.state}`}>
      <span className="watch-name">{m.label}</span>
      <span className="watch-values">{per(m.now.per_visitor)} → {per(m.new.per_visitor)}</span>
      <span className={`badge b-${m.state === "worse" ? "loser" : m.state === "fine" ? "winner" : "collecting"}`}>{WATCH[m.state] ?? m.state}</span>
    </li>
  );
}

export function Bars({ now, next }: { now: Side; next: Side }) {
  const max = Math.max(now.rate ?? 0, next.rate ?? 0, 0.0001);
  const row = (name: string, side: Side, cls: string) => (
    <div className="bar-row" title={`${name}: ${side.conversions} of ${side.visitors} visitors (${pct(side.rate, 1)})`}>
      <span className="bar-name">{name}</span>
      <span className="bar-track"><span className={`bar ${cls}`} style={{ width: `${((side.rate ?? 0) / max) * 100}%` }} /></span>
      <span className="bar-value">{pct(side.rate, 1)}</span>
    </div>
  );
  return (
    <div className="bars" role="img" aria-label={`Success rate: current ${pct(now.rate, 1)}, new version ${pct(next.rate, 1)}`}>
      {row("Current", now, "s1")}
      {row("New version", next, "s2")}
    </div>
  );
}

export function Results({ card }: { card: Of<"results"> }) {
  if (card.status === "running" || card.status === "pending") return <Pending text="Getting the latest numbers from Flagsmith" />;
  if (card.error || !card.now || !card.new) return <Failed text={`Couldn't get the numbers: ${card.error ?? "no results yet"}`} />;
  const event = card.goal ?? "success"; // the server sends the goal as words ("signup completed")
  const range = card.lift_low != null && card.lift_high != null ? `likely between ${signed(card.lift_low)} and ${signed(card.lift_high)}` : "";
  return (
    <div className="card test results">
      <div className="results-head">
        <p className="label">Results</p>
        <span className={`badge b-${card.badge}`}>{BADGE[card.badge ?? "collecting"]}</span>
      </div>
      <p className="results-sentence">{card.sentence}</p>
      {card.outlook?.text && <p className="small muted">{card.outlook.text}</p>}
      {card.metrics?.filter((m) => m.money).map((m) => <p key={m.label} className="small">{m.label}: {m.money!.text}.</p>)}
      {card.badge === "collecting" && card.next_update_minutes != null && (
        <p className="small muted">
          Flagsmith updates these numbers every 5 minutes{card.next_update_minutes > 0 ? `; next update in about ${card.next_update_minutes} min` : ""}.
        </p>
      )}
      <dl className="tiles">
        <div><dt>Chance the new version is better</dt><dd>{pct(card.chance_to_win)}</dd></div>
        <div><dt>Change in success rate</dt><dd>{signed(card.lift)}</dd>{range && <span className="tile-note">{range}</span>}</div>
        <div><dt>Visitors so far</dt><dd>{(card.now.visitors + card.new.visitors).toLocaleString()}</dd></div>
      </dl>
      <p className="small muted">Success rate: share of visitors with “{event}”</p>
      <Bars now={card.now} next={card.new} />
      <table className="results-table">
        <thead><tr><th scope="col">Version</th><th scope="col">Visitors</th><th scope="col">Succeeded</th><th scope="col">Rate</th></tr></thead>
        <tbody>
          <tr><th scope="row">Current</th><td>{card.now.visitors}</td><td>{card.now.conversions}</td><td>{pct(card.now.rate, 1)}</td></tr>
          <tr><th scope="row">New version</th><td>{card.new.visitors}</td><td>{card.new.conversions}</td><td>{pct(card.new.rate, 1)}</td></tr>
        </tbody>
      </table>
      {(card.metrics?.filter((m) => m.role === "watch").length ?? 0) > 0 && (
        <>
          <p className="small muted">Keeping an eye on (per visitor, current → new)</p>
          <ul className="watch-list">{card.metrics!.filter((m) => m.role === "watch").map((m) => <WatchRow key={m.label} m={m} />)}</ul>
        </>
      )}
      {card.rounds && card.rounds.sent < card.rounds.total && <RoundsBar rounds={card.rounds} />}
      {!card.split_ok && <p className="small">Visitors weren&apos;t split evenly between the versions, so wait before deciding.</p>}
    </div>
  );
}

export function Shipped({ card }: { card: Of<"shipped"> }) {
  if (card.status === "running" || card.status === "pending") return <Pending text="Finishing the test" />;
  if (card.error) return <Failed text={`Couldn't finish the test: ${card.error}`} />;
  return (
    <div className="card test">
      <p className="label">Winner picked</p>
      <p>{card.winner === "new" ? "The new version now goes to every visitor." : "Every visitor keeps the current version."} The test is finished.</p>
    </div>
  );
}

// The test's results as a PDF, made fresh when opened (send_report).
export function Report({ card }: { card: Of<"report"> }) {
  if (card.status === "running" || card.status === "pending") return <Pending text="Making the report" />;
  if (card.error || !card.url) return <Failed text={card.error ?? "The report couldn't be made this time."} />;
  return (
    <div className="card test">
      <p className="label">Report</p>
      <p>{card.title ?? "Test results"}, as a PDF you can download or send on.</p>
      <div className="chips"><a className="btn" href={card.url} download>Download the report</a></div>
    </div>
  );
}
