"use client";

import type { ActivitySource, ActivityStatus } from "@/lib/api";
import { useEffect, useRef, useState } from "react";

// The live status of what Twig does in the background: the Flagsmith test, and the live link's build
// on Vercel (or whatever hosts the site). The server writes every word and every time; this card only
// counts down to them. Styling is deliberately plain: the look gets its own pass later.

const NAME: Record<ActivitySource, string> = { flagsmith: "Flagsmith", vercel: "Vercel", host: "Your site's host" };
const STATE: Record<ActivityStatus["state"], string> = { working: "Working", waiting: "Waiting", done: "Done", failed: "Stopped" };

/** A provider's logo. Flagsmith's comes from /brand/flagsmith.svg; until that file is there, the name alone shows. */
export function BrandMark({ source, size = 18 }: { source: ActivitySource; size?: number }) {
  const [missing, setMissing] = useState(false);
  const img = useRef<HTMLImageElement>(null);
  useEffect(() => {  // the image can fail before React is listening: check once it is
    if (img.current?.complete && !img.current.naturalWidth) setMissing(true);
  }, []);
  if (source === "vercel") {
    return (
      <svg className="brand-mark" width={size} height={size} viewBox="0 0 76 65" aria-hidden>
        <path d="M37.5 0 75 65H0z" fill="currentColor" />
      </svg>
    );
  }
  if (source === "flagsmith" && !missing) {
    // eslint-disable-next-line @next/next/no-img-element -- a small static logo; next/image adds nothing here
    return <img ref={img} className="brand-mark" src="/brand/flagsmith.svg" alt="" width={size} height={size} onError={() => setMissing(true)} />;
  }
  return null;
}

/** "Powered by Flagsmith" and the like, for pages that show a provider's numbers. */
export function PoweredBy({ source }: { source: ActivitySource }) {
  return (
    <span className="powered-by">
      <BrandMark source={source} size={14} />
      <span>Powered by {NAME[source]}</span>
    </span>
  );
}

/** The time now, every second while `ticking`; null until the page is running (no clock in server HTML). */
function useNow(ticking: boolean): number | null {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    const tick = () => setNow(Date.now() / 1000);
    const first = setTimeout(tick, 0);
    const id = ticking ? setInterval(tick, 1000) : undefined;
    return () => { clearTimeout(first); clearInterval(id); };
  }, [ticking]);
  return now;
}

const clock = (t: number) => new Date(t * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

/** 0:42, 3:10, 16:05: how long, as a running clock. */
function span(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function minutes(seconds: number): string {
  const m = Math.ceil(seconds / 60);
  return m <= 1 ? "About a minute" : `About ${m} min`;
}

/** The one line that says how long is left and when each part lands. */
function Eta({ status, now }: { status: ActivityStatus; now: number | null }) {
  const eta = status.eta;
  if (!eta || now == null) return null;
  const left = eta.final_at - now;
  if (eta.visitors_in_at != null) {
    const inBy = eta.visitors_in_at > now ? `all visitors in by ${clock(eta.visitors_in_at)}` : "all visitors are in";
    return (
      <p className="activity-eta">
        <strong>{left > 0 ? `${minutes(left)} left.` : "Finishing now."}</strong>
        <span> {inBy.charAt(0).toUpperCase() + inBy.slice(1)}, final Flagsmith numbers by {clock(eta.final_at)}.</span>
      </p>
    );
  }
  const took = status.started_at ? now - status.started_at : null;
  return (
    <p className="activity-eta">
      <strong>{eta.label ?? `Ready by about ${clock(eta.final_at)}`}</strong>
      {took != null && <span> {span(took)} so far.</span>}
    </p>
  );
}

/** `onStart` (Flagsmith, test set up, for the chat's owner while the agent is free) asks the agent to start it. */
/** Visitors in so far, out of all planned, moving live while a round arrives. */
export function VisitorsBar({ status, compact = false }: { status: ActivityStatus; compact?: boolean }) {
  const p = status.progress;
  if (!p || !p.total) return null;
  const a = status.arriving;
  const rounds = p.rounds || 1;
  const fill = (i: number) => (i < (p.rounds_done ?? 0) ? 1 : a && i === (p.rounds_done ?? 0) ? a.done / a.of : 0);
  return (
    <div className={`visitors-bar${compact ? " compact" : ""}`}>
      <div className="visitors-track" role="progressbar" aria-valuemin={0} aria-valuemax={p.total} aria-valuenow={p.done}
        aria-label={`${p.done} of ${p.total} ${p.label}`}>
        {Array.from({ length: rounds }, (_, i) => (
          <span key={i} className={`visitors-round${a && i === (p.rounds_done ?? 0) ? " arriving" : ""}`}>
            <span style={{ width: `${Math.min(1, fill(i)) * 100}%` }} />
          </span>
        ))}
      </div>
      <p className="visitors-note">
        <strong>{p.done.toLocaleString()}</strong> of {p.total.toLocaleString()} {p.label}
        {a ? <>, round {a.round} of {a.rounds} arriving now</> : p.rounds ? <>, {p.rounds_done} of {p.rounds} rounds done</> : null}
      </p>
    </div>
  );
}

/** The live status, pinned just above the message box while background work runs (the full card is in the thread). */
export function LiveStrip({ status, onOpen }: { status: ActivityStatus; onOpen?: () => void }) {
  const now = useNow(true);
  const left = status.eta && now != null ? status.eta.final_at - now : null;
  return (
    <button type="button" className="live-strip" onClick={onOpen} data-track="Show test status" aria-label={`${status.headline}. Show the full status`}>
      <span className="live-strip-head" role="status" aria-live="polite">
        <BrandMark source={status.source} size={16} />
        <span className="live-strip-text">{status.headline}</span>
        {left != null && <span className="live-strip-eta">{left > 0 ? `${minutes(left)} left` : "Finishing now"}</span>}
      </span>
      <VisitorsBar status={status} compact />
    </button>
  );
}

export function ActivityCard({ status, onStart }: { status: ActivityStatus; onStart?: () => void }) {
  const live = status.state === "working" || status.state === "waiting";
  const now = useNow(live);
  const [first, ...rest] = status.log;
  const recalculated = status.log.find((a) => a.text.startsWith("Flagsmith recalculated"))?.at ?? 0;
  const shown = first ? [first, ...rest.slice(0, 3)] : [];
  const older = rest.slice(3);
  return (
    <section id={`activity-${status.source}`} className={`card activity a-${status.state}`} aria-label={`${NAME[status.source]}: ${status.headline}`}>
      <header className="activity-head">
        {status.dashboard_url ? (
          <a className="activity-brand" href={status.dashboard_url} target="_blank" rel="noreferrer" title="Open this test in Flagsmith">
            <BrandMark source={status.source} />
            <span>{NAME[status.source]}</span>
          </a>
        ) : (
          <span className="activity-brand">
            <BrandMark source={status.source} />
            <span>{NAME[status.source]}</span>
          </span>
        )}
        <span className={`activity-state s-${status.state}`}>
          <span className="activity-dot" aria-hidden />
          {STATE[status.state]}
        </span>
      </header>

      <p className="activity-headline" aria-live="polite">{status.headline}</p>
      <Eta status={status} now={now} />

      {status.progress && <VisitorsBar status={status} />}

      {live && now != null && status.next.length > 0 && (
        <ul className="activity-next">
          {status.next.map((n) => (
            <li key={n.label}>
              <span>{n.label}</span>
              <span className="activity-clock">{n.at - now > 1 ? `in ${span(n.at - now)}` : "any moment now"}</span>
            </li>
          ))}
        </ul>
      )}

      {shown.length > 0 && (
        <ol className="activity-log">
          {shown.map((a, i) => (
            <li key={`${a.at}-${i}`} className={i === 0 ? "latest" : ""}>
              <time dateTime={new Date(a.at * 1000).toISOString()}>{clock(a.at)}</time>
              <span>{a.text}</span>
            </li>
          ))}
        </ol>
      )}
      {status.source === "flagsmith" && status.dashboard_url && /\/experiments\/\d+$/.test(status.dashboard_url) && (
        // Flagsmith's own experiment page, live and read-only, right in the chat (served from our site)
        <div className="flagsmith-embed">
          {/* reloads whenever Flagsmith recalculates (the server pushes that into this card), so its graphs stay live */}
          <iframe key={recalculated} src={status.dashboard_url} title="This test on Flagsmith's dashboard" loading="lazy" />
        </div>
      )}

      {(onStart && status.can_start) || status.dashboard_url ? (
        <div className="chips">
          {onStart && status.can_start && <button type="button" className="btn" onClick={onStart}>Start the test</button>}
          {status.dashboard_url && <a className="chip" href={status.dashboard_url} target="_blank" rel="noreferrer">Open full size</a>}
        </div>
      ) : null}

      {older.length > 0 && (
        <details className="activity-older">
          <summary>{older.length} earlier {older.length === 1 ? "step" : "steps"}</summary>
          <ol className="activity-log">
            {older.map((a, i) => (
              <li key={`${a.at}-${i}`}>
                <time dateTime={new Date(a.at * 1000).toISOString()}>{clock(a.at)}</time>
                <span>{a.text}</span>
              </li>
            ))}
          </ol>
        </details>
      )}
    </section>
  );
}
