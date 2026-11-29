"use client";

import { useState } from "react";
import type { Question as Q } from "@/lib/api";

type Answer = Record<string, string | string[]>;

// The agent asking something with choices (opencode's question tool).
// - Pick one: a tap sends it (when it's the only part of the question).
// - Pick several (e.g. what a test should keep an eye on): options toggle like checkboxes, in the
//   order they were picked, so the first pick is marked as the main one; Continue sends them.
// A short text box when the question allows its own answer.
export function Question({ q, canAct, onAnswer }: { q: Q; canAct: boolean; onAnswer: (answer: Answer) => Promise<void> }) {
  const [picked, setPicked] = useState<Record<string, string[]>>({});
  const [own, setOwn] = useState<Record<string, string>>({});
  const [sending, setSending] = useState(false);
  const instant = q.fields.length === 1 && !q.fields[0].multiple;

  async function send(answer: Answer) {
    setSending(true);
    await onAnswer(answer);
    setSending(false);
  }

  const choose = (key: string, value: string, multiple: boolean) => {
    if (instant) return void send({ [key]: value });
    setPicked((p) => {
      const now = p[key] ?? [];
      if (!multiple) return { ...p, [key]: [value] };
      return { ...p, [key]: now.includes(value) ? now.filter((v) => v !== value) : [...now, value] };
    });
  };

  const valueOf = (f: Q["fields"][number]): string | string[] | null => {
    const mine = own[f.key]?.trim();
    const list = [...(picked[f.key] ?? []), ...(mine ? [mine] : [])];
    if (!list.length) return null;
    return f.multiple ? list : list[0];
  };
  const complete = q.fields.every((f) => valueOf(f) !== null);

  return (
    <div className="card question">
      <p className="label">The agent is asking</p>
      {q.fields.map((f) => {
        const mine = picked[f.key] ?? [];
        return (
          <fieldset key={f.key} className="q-field" disabled={!canAct || sending}>
            {f.title && <legend className="q-title">{f.title}</legend>}
            {f.description && <p className="q-lede">{f.description}</p>}
            {f.multiple && !f.description && <p className="q-hint">Pick as many as you like. Your first pick is the main one.</p>}
            <div className="q-options" role={f.multiple ? "group" : undefined}>
              {f.options.map((o) => {
                const at = mine.indexOf(o.value);
                return (
                  <button key={o.value} type="button" aria-pressed={at >= 0}
                    className={`q-option${f.multiple ? " multi" : ""}${at >= 0 ? " on" : ""}`} onClick={() => choose(f.key, o.value, f.multiple)}>
                    {f.multiple && <span className="q-check" aria-hidden />}
                    <span className="q-text">
                      <span className="q-label">{o.label}{f.multiple && at === 0 && <span className="q-main">Main goal</span>}</span>
                      {o.description && <span className="q-desc">{o.description}</span>}
                    </span>
                  </button>
                );
              })}
            </div>
            {f.custom && (
              <div className="q-own">
                <label className="sr-only" htmlFor={`own-${q.id}-${f.key}`}>Your own answer</label>
                <input id={`own-${q.id}-${f.key}`} placeholder="Or write your own" value={own[f.key] ?? ""}
                  onChange={(e) => setOwn((o) => ({ ...o, [f.key]: e.target.value }))}
                  onKeyDown={(e) => { if (e.key === "Enter" && instant && own[f.key]?.trim()) void send({ [f.key]: own[f.key].trim() }); }} />
                {instant && <button type="button" className="chip" disabled={!own[f.key]?.trim()} onClick={() => void send({ [f.key]: own[f.key].trim() })}>Send</button>}
              </div>
            )}
          </fieldset>
        );
      })}
      {!instant && canAct && (
        <div className="chips">
          <button type="button" className="btn" disabled={!complete || sending}
            onClick={() => void send(Object.fromEntries(q.fields.map((f) => [f.key, valueOf(f)!])))}>
            Continue
          </button>
        </div>
      )}
    </div>
  );
}
