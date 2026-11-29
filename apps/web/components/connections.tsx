"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { BrandMark } from "./activity";
import { api, type GitHubStatus, type ShopifyStatus, type SlackStatus, type DiscordStatus, type VercelStatus, type WhatsAppCode, type WordPressStatus, type WhatsAppStatus } from "@/lib/api";

// Connections, one row each (after recruit's /connect). GitHub and WhatsApp are connectable today;
// the other rows say plainly how they're handled instead of showing dead buttons.
export function Connections() {
  const [gh, setGh] = useState<GitHubStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<GitHubStatus>("/api/github").then(setGh).catch(() => setGh(null));
  useEffect(() => {
    void load();
  }, []);

  async function disconnect() {
    setBusy(true);
    await api("/api/github/disconnect", { method: "POST" }).catch(() => {});
    await load();
    setBusy(false);
  }

  return (
    <ul className="connect-list">
      <li className="connect-item">
        <div>
          <strong>GitHub</strong>
          <span className="connect-note">
            {gh?.connected
              ? `Connected as @${gh.login}. Changes are saved to your code as you, and only go live when you approve.`
              : gh?.expired
                ? `@${gh.login}'s access expired. Connect again to keep working.`
                : "Pick the sites you want to improve. The agent works in its own copy; your live site only changes when you approve."}
          </span>
        </div>
        <div className="connect-actions-row">
          <span className={`connect-state${gh?.connected ? " on" : ""}`}>{gh?.connected ? "Connected" : "Not connected"}</span>
          {gh?.connected ? (
            <button type="button" className="chip" onClick={disconnect} disabled={busy}>Disconnect</button>
          ) : (
            <a className="btn" href="/auth/github?next=/connect">Connect GitHub</a>
          )}
        </div>
      </li>
      <WhatsAppRow />
      <SlackRow />
      <DiscordRow />
      <ShopifyRow />
      <WordPressRow />
      <li className="connect-item">
        <div>
          <strong className="connect-brand"><BrandMark source="flagsmith" size={16} />Flagsmith</strong>
          <span className="connect-note">Handled for you: experiments run in the team&apos;s Flagsmith, so you don&apos;t need an account.</span>
        </div>
        <span className="connect-state on">Managed</span>
      </li>
      <VercelRow />
    </ul>
  );
}

// WhatsApp links by code: we show a short code, the user sends it to the bot from their phone,
// and the bot ties that number to this account. The row checks back until the link lands.
function WhatsAppRow() {
  const [wa, setWa] = useState<WhatsAppStatus | null>(null);
  const [code, setCode] = useState<WhatsAppCode | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<WhatsAppStatus>("/api/whatsapp").then(setWa).catch(() => setWa(null));
  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    if (!code) return;
    const poll = setInterval(async () => {
      const next = await api<WhatsAppStatus>("/api/whatsapp").catch(() => null);
      if (next?.connected) {
        setWa(next);
        setCode(null);
        window.dispatchEvent(new Event("le:whatsapp"));
      }
    }, 3000);
    const expire = setTimeout(() => setCode(null), code.minutes * 60_000);
    return () => {
      clearInterval(poll);
      clearTimeout(expire);
    };
  }, [code]);

  async function start() {
    setBusy(true);
    setCode(await api<WhatsAppCode>("/api/whatsapp/link", { method: "POST" }).catch(() => null));
    setBusy(false);
  }

  async function disconnect() {
    setBusy(true);
    await api("/api/whatsapp/disconnect", { method: "POST" }).catch(() => {});
    await load();
    window.dispatchEvent(new Event("le:whatsapp"));
    setBusy(false);
  }

  return (
    <li className="connect-item">
      <div>
        <strong>WhatsApp</strong>
        <span className="connect-note" aria-live="polite">
          {wa?.connected ? (
            `Linked to ${wa.phone}. Ask for changes and approve tests from WhatsApp.`
          ) : code ? (
            <>
              Send <span className="connect-code">{code.code}</span> to {code.number ?? "the Twigs number"} on WhatsApp
              within {code.minutes} minutes. This page updates when it&apos;s linked.
            </>
          ) : wa && !wa.configured ? (
            "The WhatsApp number isn't set up on this server yet."
          ) : (
            "Ask for changes, see previews and approve tests from WhatsApp."
          )}
        </span>
      </div>
      <div className="connect-actions-row">
        <span className={`connect-state${wa?.connected ? " on" : ""}`}>
          {wa?.connected ? "Connected" : code ? "Waiting" : "Not connected"}
        </span>
        {wa?.connected ? (
          <button type="button" className="chip" onClick={disconnect} disabled={busy}>Disconnect</button>
        ) : code?.open_url ? (
          <a className="btn" href={code.open_url} target="_blank" rel="noreferrer">Open WhatsApp</a>
        ) : (
          wa?.configured && !code && (
            <button type="button" className="btn" onClick={start} disabled={busy}>Connect WhatsApp</button>
          )
        )}
      </div>
    </li>
  );
}

// Slack: "Add to Slack" installs Twigs in your workspace and links you in the same step (Slack's
// own consent screen; the server redirect comes back to /connect?slack=connected). Then DM the app.
function SlackRow() {
  const [st, setSt] = useState<SlackStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<SlackStatus>("/api/slack").then(setSt).catch(() => setSt(null));
  useEffect(() => {
    void load();
  }, []);

  async function disconnect() {
    setBusy(true);
    await api("/api/slack/disconnect", { method: "POST" }).catch(() => {});
    await load();
    setBusy(false);
  }

  return (
    <li className="connect-item">
      <div>
        <strong>Slack</strong>
        <span className="connect-note">
          {st?.connected
            ? `Linked in ${st.team ?? "your workspace"}. Message the Twigs app to ask for changes and approve tests.`
            : st && !st.configured
              ? "Slack isn't set up on this server yet."
              : "Ask for changes, see previews and approve tests from a Slack DM."}
        </span>
      </div>
      <div className="connect-actions-row">
        <span className={`connect-state${st?.connected ? " on" : ""}`}>{st?.connected ? "Connected" : "Not connected"}</span>
        {st?.connected ? (
          <button type="button" className="chip" onClick={disconnect} disabled={busy}>Disconnect</button>
        ) : (
          st?.configured && <a className="btn" href="/auth/slack">Add to Slack</a> /* a server redirect to Slack */
        )}
      </div>
    </li>
  );
}

// Discord: "Add to Discord" adds the Twigs bot to your server and links you in the same step.
// Then type /twig and the change in any channel the bot can see (or its DM).
function DiscordRow() {
  const [st, setSt] = useState<DiscordStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<DiscordStatus>("/api/discord").then(setSt).catch(() => setSt(null));
  useEffect(() => {
    void load();
  }, []);

  async function disconnect() {
    setBusy(true);
    await api("/api/discord/disconnect", { method: "POST" }).catch(() => {});
    await load();
    setBusy(false);
  }

  return (
    <li className="connect-item">
      <div>
        <strong>Discord</strong>
        <span className="connect-note">
          {st?.connected
            ? "Linked. Type /twig and what you want to change in your server."
            : st && !st.configured
              ? "Discord isn't set up on this server yet."
              : "Ask for changes with /twig, see previews and approve tests in Discord."}
        </span>
      </div>
      <div className="connect-actions-row">
        <span className={`connect-state${st?.connected ? " on" : ""}`}>{st?.connected ? "Connected" : "Not connected"}</span>
        {st?.connected ? (
          <button type="button" className="chip" onClick={disconnect} disabled={busy}>Disconnect</button>
        ) : (
          st?.configured && <a className="btn" href="/auth/discord">Add to Discord</a> /* a server redirect to Discord */
        )}
      </div>
    </li>
  );
}

// Shopify: connect a store (Shopify's own consent screen), give the storefront password if the
// store has one (development stores always do), switch the Twigs app embed on in the theme (one
// Save in Shopify's theme editor), then use it as a project: tests go live after you approve.
function ShopifyRow() {
  const router = useRouter();
  const [st, setSt] = useState<ShopifyStatus | null>(null);
  const [shop, setShop] = useState("");
  const [passwords, setPasswords] = useState<Record<string, string>>({});
  const [askPassword, setAskPassword] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);

  const load = () => api<ShopifyStatus>("/api/shopify").then(setSt).catch(() => setSt(null));
  useEffect(() => {
    void load();
  }, []);

  async function savePassword(store: string) {
    setBusy(true);
    await api(`/api/shopify/${store}/password`, { method: "POST", body: JSON.stringify({ password: passwords[store] ?? "" }) }).catch(() => {});
    setPasswords((p) => ({ ...p, [store]: "" }));
    await load();
    setBusy(false);
  }

  async function makeProject(store: string) {
    setBusy(true);
    const made = await api<{ slug: string }>(`/api/shopify/${store}/project`, { method: "POST" }).catch(() => null);
    setBusy(false);
    if (made) router.push(`/home/${made.slug}`);
  }

  async function disconnect(store: string) {
    setBusy(true);
    await api(`/api/shopify/${store}/disconnect`, { method: "POST" }).catch(() => {});
    await load();
    setBusy(false);
  }

  const stores = st?.stores ?? [];
  return (
    <li className="connect-item" style={{ flexDirection: "column", alignItems: "stretch" }}>
      <div className="connect-store" style={{ paddingTop: 0 }}>
        <div>
          <strong>Shopify</strong>
          <span className="connect-note">
            {st && !st.configured
              ? "Shopify isn't set up on this server yet."
              : "Type your store's name and connect. Twigs never edits your theme; a test only reaches visitors when you approve it."}
          </span>
        </div>
        {st?.configured && (
          <form className="connect-actions-row" onSubmit={(e) => { e.preventDefault(); if (shop.trim()) window.location.assign(`/auth/shopify?shop=${encodeURIComponent(shop.trim())}`); /* a server redirect to Shopify */ }}>
            <input className="connect-field" placeholder="your-store" value={shop} onChange={(e) => setShop(e.target.value)} aria-label="Store address" />
            <button type="submit" className="btn" disabled={!shop.trim()}>Connect</button>
          </form>
        )}
      </div>
      {stores.map((s) => (
        <div key={s.shop} className="connect-store">
          <span><span className="connect-state on">Connected</span> {s.shop}</span>
          <div className="connect-actions-row">
            <button type="button" className="btn" onClick={() => (s.project ? router.push(`/home/${s.project}`) : void makeProject(s.shop))} disabled={busy}>Open</button>
            <button type="button" className="chip" onClick={() => void disconnect(s.shop)} disabled={busy}>Disconnect</button>
          </div>
          {s.embed_on === false && s.turn_on_url && (
            <span className="connect-note">
              One more step: <a href={s.turn_on_url} target="_blank" rel="noreferrer">switch Twigs on in your theme</a>, click Save, then come back.
            </span>
          )}
          {/* only stores that ask visitors for a password need this (development stores always do) */}
          {s.has_password ? (
            <span className="connect-note">Store password saved.</span>
          ) : askPassword[s.shop] ? (
            <form className="connect-actions-row" onSubmit={(e) => { e.preventDefault(); void savePassword(s.shop); }}>
              <input className="connect-field" type="password" placeholder="Store password" autoFocus
                value={passwords[s.shop] ?? ""} onChange={(e) => setPasswords((p) => ({ ...p, [s.shop]: e.target.value }))} aria-label={`Store password for ${s.shop}`} />
              <button type="submit" className="chip" disabled={busy || !(passwords[s.shop] ?? "").trim()}>Save</button>
            </form>
          ) : (
            <button type="button" className="chip" onClick={() => setAskPassword((a) => ({ ...a, [s.shop]: true }))}>Store asks visitors for a password?</button>
          )}
        </div>
      ))}
    </li>
  );
}

// WordPress: no OAuth in WordPress itself, so the Twigs plugin does it. Install the plugin, click
// "Connect to Twigs" in WordPress (Settings → Twigs), approve here, and you land in the site's project.
function WordPressRow() {
  const router = useRouter();
  const [st, setSt] = useState<WordPressStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<WordPressStatus>("/api/wordpress").then(setSt).catch(() => setSt(null));
  useEffect(() => {
    void load();
  }, []);

  async function disconnect(site: string) {
    setBusy(true);
    await api("/api/wordpress/disconnect", { method: "POST", body: JSON.stringify({ site }) }).catch(() => {});
    await load();
    setBusy(false);
  }

  const sites = st?.sites ?? [];
  return (
    <li className="connect-item" style={{ flexDirection: "column", alignItems: "stretch" }}>
      <div className="connect-store" style={{ paddingTop: 0 }}>
        <div>
          <strong>WordPress</strong>
          <span className="connect-note">
            {st && !st.configured
              ? "WordPress isn't set up on this server yet."
              : "Install the Twigs plugin, then click Connect to Twigs in WordPress (Settings → Twigs). Your live site only changes when you approve."}
          </span>
        </div>
        {st?.configured && <a className="btn" href="/api/wordpress/plugin.zip">Download plugin</a>}
      </div>
      {sites.map((s) => (
        <div key={s.site} className="connect-store">
          <span><span className="connect-state on">Connected</span> {s.name || s.site}</span>
          <div className="connect-actions-row">
            {s.project && <button type="button" className="btn" onClick={() => router.push(`/home/${s.project}`)}>Open</button>}
            <button type="button" className="chip" onClick={() => void disconnect(s.site)} disabled={busy}>Disconnect</button>
          </div>
        </div>
      ))}
    </li>
  );
}

// Vercel: install the Twig Bot integration on your own Vercel account or team. Every repo you add
// then gets its own Vercel project (the one already linked to it, or a new one), and each change's
// live link is that project's preview of the change's branch.
function VercelRow() {
  const [st, setSt] = useState<VercelStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = () => api<VercelStatus>("/api/vercel").then(setSt).catch(() => setSt(null));
  useEffect(() => {
    void load();
  }, []);

  async function disconnect() {
    setBusy(true);
    await api("/api/vercel/disconnect", { method: "POST" }).catch(() => {});
    await load();
    setBusy(false);
  }

  const projects = st?.projects ?? [];
  return (
    <li className="connect-item" style={{ flexDirection: "column", alignItems: "stretch" }}>
      <div className="connect-store" style={{ paddingTop: 0 }}>
        <div>
          <strong className="connect-brand"><BrandMark source="vercel" size={14} />Vercel</strong>
          <span className="connect-note">
            {st && !st.configured
              ? "Vercel isn't set up on this server yet."
              : st?.connected
                ? `Connected to ${st.account ? `${st.team ? "team " : ""}${st.account}` : "your Vercel account"}. Each of your sites gets its own Vercel project, and every change gets its own live version.`
                : "Connect your Vercel account so each change gets its own live version, built on your Vercel. Without it you still get before and after pictures."}
          </span>
        </div>
        <div className="connect-actions-row">
          <span className={`connect-state${st?.connected ? " on" : ""}`}>{st?.connected ? "Connected" : "Not connected"}</span>
          {st?.connected ? (
            <button type="button" className="chip" onClick={disconnect} disabled={busy}>Disconnect</button>
          ) : (
            st?.configured && <a className="btn" href="/auth/vercel?next=/connect">Connect Vercel</a>
          )}
        </div>
      </div>
      {projects.map((p) => (
        <div key={p.project} className="connect-store">
          <span>
            <span className={`connect-state${p.error ? "" : " on"}`}>{p.error ? "Needs attention" : "Linked"}</span> {p.title}
            {p.vercel_project && <span className="muted"> (Vercel project “{p.vercel_project}”)</span>}
          </span>
          {p.error && <span className="connect-note">{p.error}</span>}
        </div>
      ))}
    </li>
  );
}
