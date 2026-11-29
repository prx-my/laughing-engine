"use client";

import type { Card, Chat } from "@/lib/api";
import { useId, useState } from "react";

// The journey of one change, at a glance. Every stage is worked out from the chat (the agent's tool
// cards and the chat's status), so the rail can never disagree with the conversation.

type State = "done" | "current" | "todo";
type Stage = { key: string; label: string; state: State; detail: string };

const host = (url: string) => {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
};

export function stagesOf(chat: Chat): Stage[] {
  const cards = chat.messages.flatMap((m) => m.cards ?? []);
  const previews = cards.filter((c): c is Extract<Card, { kind: "preview" }> => c.kind === "preview" && !!c.shots);
  const lives = cards.filter((c): c is Extract<Card, { kind: "live" }> => c.kind === "live" && !c.error);
  const liveUrl = chat.chat?.live_url ?? lives.findLast((c) => c.live_url)?.live_url ?? null;
  const asked = chat.messages.find((m) => m.who === "you")?.text ?? "";
  const n = previews.length;

  const building: State = n ? "done" : chat.messages.length ? "current" : "todo";
  const preview: State = lives.length ? "done" : n ? "current" : "todo";
  const live: State = liveUrl ? "done" : lives.length ? "current" : "todo";

  return [
    { key: "asked", label: "You asked", state: chat.messages.length ? "done" : "current", detail: asked ? `“${asked.length > 70 ? asked.slice(0, 70) + "…" : asked}”` : "Describe a change" },
    { key: "building", label: "Making the change", state: building, detail: building === "done" ? "Done on its own copy of your site" : "In its own copy; your real site isn't touched" },
    {
      key: "preview", label: "Preview", state: preview,
      detail: n ? `${n === 1 ? "1 version" : `${n} versions`} shown${preview === "current" && !chat.busy ? " · waiting for you" : ""}` : "Before/after pictures appear here",
    },
    {
      key: "live", label: "Live preview link", state: live,
      detail: liveUrl ? host(liveUrl) : live === "current" ? "Building the link" : "After you approve",
    },
    { key: "experiment", label: "Test with visitors", state: "todo", detail: "Half your visitors see the new version" },
    { key: "winner", label: "Pick the winner", state: "todo", detail: "Keep the version that does better" },
  ];
}

export function StageRail({ chat }: { chat: Chat }) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  const stages = stagesOf(chat);
  const current = stages.find((s) => s.state === "current");
  const next = stages.find((s) => s.state === "todo");
  const heading = current ? current.label : next ? `Next: ${next.label.toLowerCase()}` : "All done";

  return (
    <aside className="stages" aria-label="Change progress" onKeyDown={(event) => {
      if (event.key === "Escape") setOpen(false);
    }}>
      <button className="stage-trigger" type="button" aria-expanded={open} aria-controls={panel}
        aria-label={`Progress of this change: ${heading}`} onClick={() => setOpen((value) => !value)}>
        <span className="stage-dots" aria-hidden="true">
          {stages.map((s) => <span key={s.key} className={`stage-dot ${s.state}`} title={s.label} />)}
        </span>
        <span className="stage-compact" aria-hidden="true">Progress</span>
      </button>
      <div className="stage-panel" id={panel} hidden={!open}>
        <p className="label">Progress</p>
        <p className="stage-now">{heading}</p>
        <ol className="stage-list">
          {stages.map((s) => (
            <li key={s.key} className={`stage ${s.state}`}>
              <span className="stage-mark" aria-hidden />
              <span className="stage-text">
                <span className="stage-label">{s.label}<span className="sr-only"> ({s.state === "done" ? "done" : s.state === "current" ? "now" : "not yet"})</span></span>
                <span className="stage-detail">{s.detail}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </aside>
  );
}
