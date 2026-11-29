"use client";

import { useRef, useState } from "react";
import type { Card } from "@/lib/api";

type PreviewCard = Extract<Card, { kind: "preview" }>;
type LiveCard = Extract<Card, { kind: "live" }>;

// The agent's show_preview call: before/after, desktop or phone. Approve just sends a message;
// the agent decides what happens next.
export function Preview({ card, latest, canAct, onApprove, onChange }: {
  card: PreviewCard;
  latest: boolean;
  canAct: boolean;
  onApprove: () => void;
  onChange: () => void;
}) {
  const [size, setSize] = useState<"desktop" | "mobile">("mobile"); // a phone shot is readable at card size
  // Full-page shots are taller than the card: each scrolls in its frame, and both move together
  // so Now and New version always show the same part of the page.
  const frames = useRef<(HTMLDivElement | null)[]>([]);
  const syncing = useRef(false);
  const follow = (from: number) => {
    if (syncing.current) return;
    const a = frames.current[from], b = frames.current[1 - from];
    if (!a || !b) return;
    syncing.current = true;
    const share = a.scrollTop / Math.max(1, a.scrollHeight - a.clientHeight);
    b.scrollTop = share * (b.scrollHeight - b.clientHeight);
    requestAnimationFrame(() => { syncing.current = false; });
  };

  if (card.status === "running" || card.status === "pending") {
    return <div className="card"><p className="thinking">Taking screenshots of your site</p></div>;
  }
  if (card.error || !card.shots) {
    return <div className="card card-error"><p className="small">Couldn&apos;t take the screenshots: {card.error ?? "no pictures came back"}</p></div>;
  }
  return (
    <figure className="card preview">
      <div className="preview-head">
        <p className="label">Preview{card.path && card.path !== "/" ? ` · ${card.path}` : ""}</p>
        <div className="seg" role="group" aria-label="Screen size">
          {(["mobile", "desktop"] as const).map((s) => (
            <button key={s} type="button" aria-pressed={size === s} onClick={() => setSize(s)}>{s === "desktop" ? "Desktop" : "Phone"}</button>
          ))}
        </div>
      </div>
      {card.summary && <figcaption>{card.summary}</figcaption>}
      <div className={`shots ${size}`}>
        {(["before", "after"] as const).map((side, i) => (
          <div key={side} className="shot">
            <a className="label" href={card.shots![side][size]} target="_blank" rel="noreferrer" title="Open full size">
              {side === "before" ? "Now" : "New version"} ↗
            </a>
            <div className="shot-frame scroll-slim" ref={(el) => { frames.current[i] = el; }} onScroll={() => follow(i)}
              tabIndex={0} aria-label={`${side === "before" ? "Current" : "New"} ${size} screenshot, scrolls`}>
              {/* eslint-disable-next-line @next/next/no-img-element -- screenshots come from our API, sized by the browser */}
              <img src={card.shots![side][size]} alt={`${side === "before" ? "Current" : "New"} ${size} screenshot`} loading="lazy" />
            </div>
          </div>
        ))}
      </div>
      {latest && canAct && (
        <div className="chips">
          <button type="button" className="btn" onClick={onApprove}>Looks good, publish it</button>
          <button type="button" className="chip" onClick={onChange}>Change something</button>
        </div>
      )}
    </figure>
  );
}

// The agent's publish call: the branch is pushed; the live link comes from the repo's host.
// The server watches for the link and pushes it, so `liveUrl` (from the chat) fills in by itself.
export function Live({ card, liveUrl }: { card: LiveCard; liveUrl: string | null }) {
  if (card.status === "running" || card.status === "pending") {
    return <div className="card"><p className="thinking">Putting it live on its own preview link</p></div>;
  }
  if (card.error) {
    return <div className="card card-error"><p className="small">{card.error}</p></div>;
  }
  const url = card.live_url || liveUrl;
  return (
    <div className="card live">
      <p className="label">Live preview</p>
      {url ? (
        <>
          <p>The new version is live on its own link. Your real site hasn&apos;t changed.</p>
          <div className="chips">
            <a className="btn" href={url} target="_blank" rel="noreferrer">Open the live preview</a>
            {card.github_url && <a className="chip" href={card.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}
          </div>
          <p className="live-url">{url}</p>
        </>
      ) : card.state === "failed" ? (
        <p className="small">The site&apos;s host couldn&apos;t build this version. {card.github_url && <a href={card.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}</p>
      ) : card.state === "none" ? (
        <p className="small">Saved as its own version. Your site has no preview host connected, so there&apos;s no live link yet; connect Vercel on the Connections page to get one. {card.github_url && <a href={card.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}</p>
      ) : (
        <p className="thinking">Building the live preview</p>
      )}
    </div>
  );
}
