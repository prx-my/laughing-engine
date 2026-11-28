"use client";

import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { api, type Chat as ChatData, type Message, type Tool } from "@/lib/api";
import { ArrowUp, Square } from "./icons";
import { Markdown } from "./markdown";

// The project chat. The conversation lives in the user's opencode session for this project
// (the API reads it back); live progress arrives over one event stream and the thread is
// re-read whenever a step finishes, so what's shown always matches what opencode stored.

const SUGGESTIONS = [
  { title: "Test a shorter signup form", line: "Three fields instead of six, behind a flag", prompt: "The signup form has too many fields. Test a shorter version with only name, work email and password." },
  { title: "Try a new headline", line: "A second headline to A/B test", prompt: "Test a different headline on the signup page that focuses on starting the free trial fast." },
  { title: "Explain this project", line: "What the app does and where to change it", prompt: "In a few sentences: what does this app do, and which files would a signup-form test touch?" },
];

const EMPTY: ChatData = { messages: [], permissions: [], busy: false };

// `code` spans only: the agent's replies are short, plain text with the odd file name.
function Text({ text }: { text: string }) {
  return (
    <>
      {text.split(/(`[^`\n]+`)/).map((part, i) =>
        part.startsWith("`") && part.endsWith("`") && part.length > 2 ? <code key={i}>{part.slice(1, -1)}</code> : <Fragment key={i}>{part}</Fragment>,
      )}
    </>
  );
}

// Paths come back absolute (…\.workspaces\<project>\app\page.tsx); show them from the repo root.
const shortTarget = (t: string | null) => (t ? t.replace(/^.*?[\\/]\.workspaces[\\/][^\\/]+[\\/]/, "").replaceAll("\\", "/") : "");

function Steps({ tools }: { tools: Tool[] }) {
  return (
    <ul className="steps">
      {tools.map((t, i) => (
        <li key={i} className={`step ${t.status === "error" ? "failed" : t.status}`}>
          <span className="dot" aria-hidden />
          <b>{t.name}</b>
          <span>{shortTarget(t.target)}</span>
        </li>
      ))}
    </ul>
  );
}

export function Chat({ slug, title }: { slug: string; title: string }) {
  const [chat, setChat] = useState<ChatData>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [live, setLive] = useState<Record<string, string>>({}); // streamed text per assistant message, until the thread is re-read
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const base = `/api/projects/${slug}/chat`;

  const load = useCallback(async () => {
    try {
      const data = await api<ChatData>(base);
      setChat(data);
      // drop streamed text once the stored message carries it
      setLive((l) => Object.fromEntries(Object.entries(l).filter(([id]) => !data.messages.some((m) => m.id === id && m.text))));
      setErr("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not load the chat.");
    } finally {
      setLoaded(true);
    }
  }, [base]);

  // Re-read at most every 400ms while events pour in.
  const refresh = useCallback(() => {
    if (timer.current) return;
    timer.current = setTimeout(() => {
      timer.current = null;
      void load();
    }, 400);
  }, [load]);

  useEffect(() => {
    setChat(EMPTY);
    setLive({});
    setLoaded(false);
    void load();
    const es = new EventSource(`${base}/events`);
    es.onmessage = (e) => {
      const ev = JSON.parse(e.data) as { type: string; message?: string; text?: string };
      if (ev.type === "delta" && ev.message) {
        setLive((l) => ({ ...l, [ev.message!]: (l[ev.message!] ?? "") + (ev.text ?? "") }));
        setChat((c) => (c.busy ? c : { ...c, busy: true }));
      } else {
        refresh();
      }
    };
    return () => {
      es.close();
      if (timer.current) clearTimeout(timer.current);
      timer.current = null;
    };
  }, [base, load, refresh]);

  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, live, chat.busy]);

  async function send(over?: string) {
    const t = (over ?? text).trim();
    if (!t || sending || chat.busy) return;
    setSending(true);
    setErr("");
    setText("");
    setChat((c) => ({ ...c, busy: true, messages: [...c.messages, { id: `local-${Date.now()}`, who: "you", text: t }] }));
    try {
      await api(base, { method: "POST", body: JSON.stringify({ text: t }) });
      refresh();
    } catch (e) {
      setText(t);
      setErr(e instanceof Error ? e.message : "Could not send that. Try again.");
      void load();
    } finally {
      setSending(false);
    }
  }

  async function stop() {
    await api(`${base}/stop`, { method: "POST" }).catch(() => {});
    refresh();
  }

  async function newChat() {
    await api(`${base}/new`, { method: "POST" }).catch((e) => setErr(e.message));
    setLive({});
    void load();
  }

  async function answer(id: string, decision: "once" | "reject") {
    await api(`${base}/permission/${id}`, { method: "POST", body: JSON.stringify({ decision }) }).catch((e) => setErr(e.message));
    refresh();
  }

  const shown = new Set(chat.messages.map((m) => m.id));
  const streaming = Object.entries(live).filter(([id, t]) => t && !shown.has(id));
  const empty = loaded && chat.messages.length === 0 && !chat.busy;
  const lastWithText = [...chat.messages].reverse().find((m) => m.who === "bot" && m.text);

  const composer = (
    <form className="composer" onSubmit={(e) => { e.preventDefault(); void send(); }}>
      <p className="composer-error" role="alert">{err}</p>
      <div className="input-card">
        <label htmlFor="prompt" className="sr-only">Message the agent</label>
        <textarea
          id="prompt"
          rows={1}
          value={text}
          placeholder={empty ? "Describe a change to test…" : "Reply, or ask for a change"}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              void send();
            }
          }}
        />
        {chat.busy ? (
          <button type="button" className="send" onClick={stop} aria-label="Stop the agent"><Square /></button>
        ) : (
          <button type="submit" className="send" disabled={!text.trim() || sending} aria-label="Send"><ArrowUp /></button>
        )}
      </div>
      <p className="hint">Nothing reaches visitors until you approve it.</p>
    </form>
  );

  return (
    <main className="main">
      <div className="pagebar">
        <span className="muted">{title}</span>
        {chat.messages.length > 0 && (
          <button type="button" className="rail-link" onClick={newChat} disabled={chat.busy}>New chat</button>
        )}
      </div>

      {empty ? (
        <div className="center">
          <h1 className="greeting">What should we <em>test</em>?</h1>
          {composer}
          <ul className="suggestions">
            {SUGGESTIONS.map((s) => (
              <li key={s.title}>
                <button type="button" onClick={() => void send(s.prompt)}>
                  <span className="s-title">{s.title}</span>
                  <span className="s-line">{s.line}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          <div className="scroll scroll-slim" ref={box}>
            <div className="thread" aria-live="polite">
              {!loaded && <p className="thinking">Loading</p>}
              {chat.messages.map((m: Message) =>
                m.who === "you" ? (
                  <p key={m.id} className="you"><Text text={m.text} /></p>
                ) : (
                  <div key={m.id} className="bot">
                    {m.tools && m.tools.length > 0 && <Steps tools={m.tools} />}
                    {(m.text || live[m.id]) && <Markdown text={m.text || live[m.id]} />}
                    {m.error && <p className="small" style={{ color: "var(--danger)" }}>{m.error}</p>}
                  </div>
                ),
              )}
              {streaming.map(([id, t]) => (
                <div key={id} className="bot"><Markdown text={t} /></div>
              ))}
              {chat.permissions.map((p) => (
                <div key={p.id} className="card">
                  <p className="label">The agent is asking</p>
                  <p>{p.message || `Allow ${p.action}?`}</p>
                  {p.resources.length > 0 && <p className="small muted">{p.resources.map(shortTarget).join(", ")}</p>}
                  <div className="chips">
                    <button type="button" className="btn" onClick={() => void answer(p.id, "once")}>Allow</button>
                    <button type="button" className="chip" onClick={() => void answer(p.id, "reject")}>Don&apos;t allow</button>
                  </div>
                </div>
              ))}
              {chat.busy && streaming.length === 0 && !chat.permissions.length && (
                <p className="thinking">{lastWithText ? "Working" : "Reading the repo"}</p>
              )}
            </div>
          </div>
          {composer}
        </>
      )}
    </main>
  );
}
