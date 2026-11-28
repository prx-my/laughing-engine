"use client";

import { useEffect, useState } from "react";
import { api, type Card } from "@/lib/api";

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
        {(["before", "after"] as const).map((side) => (
          <a key={side} className="shot" href={card.shots![side][size]} target="_blank" rel="noreferrer">
            <span className="label">{side === "before" ? "Now" : "New version"}</span>
            {/* eslint-disable-next-line @next/next/no-img-element -- screenshots come from our API, sized by the browser */}
            <img src={card.shots![side][size]} alt={`${side === "before" ? "Current" : "New"} ${size} screenshot`} loading="lazy" />
          </a>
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
export function Live({ card, chatId }: { card: LiveCard; chatId: string }) {
  const [live, setLive] = useState<LiveCard>(card);
  useEffect(() => setLive(card), [card]);

  // Still building: ask again every 5 seconds until the host reports the link.
  useEffect(() => {
    if (live.live_url || live.state !== "building" && live.state !== "waiting") return;
    const t = setInterval(() => {
      api<LiveCard>(`/api/chats/${chatId}/live`).then((l) => setLive((x) => ({ ...x, ...l }))).catch(() => {});
    }, 5000);
    return () => clearInterval(t);
  }, [chatId, live.live_url, live.state]);

  if (card.status === "running" || card.status === "pending") {
    return <div className="card"><p className="thinking">Putting it live on its own preview link</p></div>;
  }
  if (live.error) {
    return <div className="card card-error"><p className="small">{live.error}</p></div>;
  }
  return (
    <div className="card live">
      <p className="label">Live preview</p>
      {live.live_url ? (
        <>
          <p>The new version is live on its own link. Your real site hasn&apos;t changed.</p>
          <div className="chips">
            <a className="btn" href={live.live_url} target="_blank" rel="noreferrer">Open the live preview</a>
            {live.github_url && <a className="chip" href={live.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}
          </div>
          <p className="live-url">{live.live_url}</p>
        </>
      ) : live.state === "failed" ? (
        <p className="small">The site&apos;s host couldn&apos;t build this version. {live.github_url && <a href={live.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}</p>
      ) : live.state === "none" ? (
        <p className="small">Saved on its own branch. This repo has no preview host connected, so there&apos;s no live link. {live.github_url && <a href={live.github_url} target="_blank" rel="noreferrer">See it on GitHub</a>}</p>
      ) : (
        <p className="thinking">Building the live preview</p>
      )}
    </div>
  );
}
