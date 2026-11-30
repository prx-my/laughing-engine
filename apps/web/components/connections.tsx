"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState, type ComponentType, type ReactNode } from "react";
import { api, type GitHubStatus, type ShopifyStatus, type SlackStatus, type VercelStatus, type WhatsAppCode, type WhatsAppStatus, type WordPressStatus } from "@/lib/api";
import { connectorIds, connectors, type ConnectorId } from "@/lib/connectors";

type View = { detail?: boolean };
type State = "Checking" | "Unavailable" | "Ready" | "Connected" | "Managed" | "Waiting";
type OAuthStatus = GitHubStatus & Pick<VercelStatus, "account" | "projects"> & {
  team?: SlackStatus["team"] | VercelStatus["team"];
};
type Action = { href: string } | { run: () => void; busy: boolean };

function useStatus<T>(id: ConnectorId) {
  const [status, setStatus] = useState<T | null>();
  const reload = useCallback(() => api<T>("/api/" + id).catch(() => null).then(setStatus), [id]);
  useEffect(() => { void reload(); }, [reload]);
  return { status, reload };
}

function connectionState(status: { configured: boolean } | null | undefined, connected: boolean | undefined): State {
  if (connected) return "Connected";
  if (status === undefined) return "Checking";
  return status?.configured ? "Ready" : "Unavailable";
}

function useMutation() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(work: () => Promise<void>, failure = "That change couldn’t be saved. Try again.") {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, run };
}

function Glyph({ name }: { name: "plus" | "check" | "search" | "back" }) {
  const paths = {
    plus: "M12 5v14M5 12h14",
    check: "m5 12 4 4L19 6",
    search: "M16 16l4 4M18 11a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z",
    back: "m12 6-6 6 6 6M6 12h13",
  };
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}

function ConnectorIcon({ id, large = false }: { id: ConnectorId; large?: boolean }) {
  return (
    <span className="connector-icon" data-provider={id} aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element -- small static provider logo */}
      <img alt="" src={connectors[id].icon} width={large ? 40 : 27} height={large ? 40 : 27} />
    </span>
  );
}

function LinkAction({ href, label, className, children }: { href: string; label: string; className: string; children: ReactNode }) {
  const props = { className, "aria-label": label, title: label, children };
  if (href.startsWith("/connect/")) return <Link href={href} {...props} />;
  return <a href={href} {...props} />;
}

function ConnectAction({ action, label, quick }: { action: Action; label: string; quick: boolean }) {
  const className = quick ? "connector-quick" : "btn connector-cta";
  const body = <><Glyph name="plus" />{!quick && label}</>;
  if ("href" in action) return <LinkAction href={action.href} label={label} className={className}>{body}</LinkAction>;
  return (
    <button type="button" className={className} disabled={action.busy} onClick={action.run} aria-label={label} title={label} aria-busy={action.busy}>
      {action.busy ? <span className="connector-spinner" /> : body}
    </button>
  );
}

function ConnectionFrame({ id, detail, state, action, manage, feedback, children }: View & {
  id: ConnectorId; state: State; action?: Action; manage?: ReactNode; feedback?: ReactNode; children?: ReactNode;
}) {
  const { name, summary, description, uses } = connectors[id];
  const href = "/connect/" + id;
  const label = "Connect " + name;
  const connected = state === "Connected" || state === "Managed";

  if (!detail) {
    return (
      <li className="connector-card">
        <Link className="connector-card-link" href={href}>
          <ConnectorIcon id={id} />
          <span className="connector-card-copy"><strong>{name}</strong><span>{summary}</span></span>
        </Link>
        <div className="connector-card-action">
          {state === "Ready" && action ? <ConnectAction action={action} label={label} quick /> : (
            <span className={connected ? "connector-status on" : "connector-status"}>
              {connected && <Glyph name="check" />}{state}
            </span>
          )}
        </div>
        {feedback && <div className="connector-card-feedback">{feedback}</div>}
      </li>
    );
  }

  return (
    <article className="connector-detail">
      <header className="connector-detail-header">
        <ConnectorIcon id={id} large />
        <div className="connector-detail-title"><h1>{name}</h1><p>{summary}</p></div>
        <div className="connector-detail-action">
          {state !== "Ready" && <span className={connected ? "connector-status on" : "connector-status"}>
            {connected && <Glyph name="check" />}{state}
          </span>}
          {action && (state === "Ready" || state === "Connected") && <ConnectAction action={action} label={label} quick={false} />}
          {manage}
        </div>
      </header>
      {feedback}
      <p className="connector-description">{description}</p>
      <section className="connector-uses">
        <h2>Why connect {name}?</h2>
        <ul>{uses.map((use) => <li key={use}>{use}</li>)}</ul>
      </section>
      {children}
    </article>
  );
}

function Disconnect({ id, onDone }: { id: ConnectorId; onDone: () => Promise<void> }) {
  const { busy, error, run } = useMutation();
  return (
    <>
      <button type="button" className="chip connector-manage" disabled={busy} onClick={() => void run(async () => {
        await api("/api/" + id + "/disconnect", { method: "POST" });
        await onDone();
      })}>Disconnect</button>
      {error && <p className="notice" role="status">{error}</p>}
    </>
  );
}

function OAuthConnection({ id, detail }: View & { id: "github" | "slack" | "discord" | "vercel" }) {
  const { status, reload } = useStatus<OAuthStatus>(id);
  const connected = status?.connected;
  const returnTo = detail ? "/connect/" + id : "/connect";
  const next = id === "github" || id === "vercel" ? "?next=" + returnTo : "";
  const account = id === "github" && status?.login ? "GitHub account @" + status.login
    : id === "slack" && status?.team ? "Slack workspace " + status.team
    : id === "vercel" && status?.account ? "Vercel " + (status.team ? "team " : "account ") + status.account
    : null;
  const chat = id === "slack" || id === "discord";
  return (
    <ConnectionFrame id={id} detail={detail} state={connectionState(status, connected)}
      action={connected ? undefined : { href: "/auth/" + id + next }}
      manage={detail && connected && <>
        {chat && <a className="btn connector-cta" href={"/auth/" + id + "/chat"}>Open {connectors[id].name}</a>}
        <Disconnect id={id} onDone={reload} />
      </>}>
      {connected && (account || status.projects?.length) ? (
        <section className="connector-setup">
          <h2>Connection details</h2>
          {account && <p>{account}</p>}
          {status.projects?.map((project) => (
            <div key={project.project} className="connect-store">
              <span>{project.title}{project.vercel_project && " · " + project.vercel_project}</span>
              <span className="connector-status">{project.error ? "Needs attention" : "Linked"}</span>
              {project.error && <p className="connect-note">{project.error}</p>}
            </div>
          ))}
        </section>
      ) : id === "github" && status?.expired && <p className="notice" role="status">GitHub access expired. Connect again to keep working.</p>}
    </ConnectionFrame>
  );
}

function WhatsAppConnection({ detail }: View) {
  const { status, reload } = useStatus<WhatsAppStatus>("whatsapp");
  const { busy, error, run } = useMutation();
  const [code, setCode] = useState<WhatsAppCode | null>(null);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    if (!code) return;
    let active = true;
    const poll = setInterval(async () => {
      const latest = await api<WhatsAppStatus>("/api/whatsapp").catch(() => null);
      if (active && latest?.connected) {
        setCode(null);
        void reload();
        window.dispatchEvent(new Event("le:whatsapp"));
      }
    }, 3000);
    const expire = setTimeout(() => { setCode(null); setExpired(true); }, code.minutes * 60_000);
    return () => { active = false; clearInterval(poll); clearTimeout(expire); };
  }, [code, reload]);

  function start() {
    const chat = window.open("about:blank", "_blank");
    if (chat) chat.opener = null;
    setExpired(false);
    void run(async () => {
      try {
        const link = await api<WhatsAppCode>("/api/whatsapp/link", { method: "POST" });
        setCode(link);
        if (chat && !chat.closed && link.open_url) chat.location.replace(link.open_url);
        else chat?.close();
      } catch (error) {
        chat?.close();
        throw error;
      }
    }, "Couldn’t start WhatsApp linking. Try again.");
  }

  const feedback = code ? (
    <div className="connector-message" role="status">
      <p>Send <strong className="connect-code">Hi {code.code}</strong> {code.number ? "to " + code.number : "to the Twig number"} within {code.minutes} minutes to finish connecting.</p>
      {code.open_url && <a href={code.open_url} target="_blank" rel="noreferrer">Open WhatsApp again</a>}
    </div>
  ) : (error || expired) && <p className="notice" role="status">{error || "Your WhatsApp code expired. Connect again for a new code."}</p>;

  return (
    <ConnectionFrame id="whatsapp" detail={detail} state={code ? "Waiting" : connectionState(status, status?.connected)}
      action={{ run: start, busy }} feedback={feedback} manage={detail && status?.connected && (
        <Disconnect id="whatsapp" onDone={async () => { await reload(); window.dispatchEvent(new Event("le:whatsapp")); }} />
      )}>
      {status?.connected && status.phone && <p className="connect-note">Linked to {status.phone}.</p>}
    </ConnectionFrame>
  );
}

function ShopifyConnection({ detail }: View) {
  const router = useRouter();
  const { status, reload } = useStatus<ShopifyStatus>("shopify");
  const { busy, error, run } = useMutation();
  const [shop, setShop] = useState("");
  const [passwords, setPasswords] = useState<Record<string, string>>({});
  const [askPassword, setAskPassword] = useState<Record<string, boolean>>({});
  const stores = status?.stores ?? [];
  const connected = stores.length > 0;

  function openProject(store: (typeof stores)[number]) {
    void run(async () => {
      const slug = store.project ?? (await api<{ slug: string }>("/api/shopify/" + store.shop + "/project", { method: "POST" })).slug;
      router.push("/home/" + slug);
    }, "Couldn’t open the store project. Try again.");
  }

  return (
    <ConnectionFrame id="shopify" detail={detail} state={connectionState(status, connected)}
      action={status?.configured ? { href: detail ? "#connection-setup" : "/connect/shopify#connection-setup" } : undefined}>
      {(status === undefined || status?.configured) && (
        <section className="connector-setup" id="connection-setup" tabIndex={-1}>
          <h2>Connect your store</h2>
          {status?.configured && <form className="connect-actions-row" action="/auth/shopify" method="get">
            <label htmlFor="shopify-store">Store address</label>
            <input id="shopify-store" name="shop" className="connect-field" placeholder="your-store" value={shop} onChange={(event) => setShop(event.target.value)} />
            <button type="submit" className="btn" disabled={!shop.trim()}>Connect Shopify</button>
          </form>}
        </section>
      )}
      {stores.length > 0 && <section className="connector-setup">
        <h2>Connected stores</h2>
        {stores.map((store) => (
          <div key={store.shop} className="connector-account">
            <div className="connect-store">
              <strong>{store.shop}</strong>
              <div className="connect-actions-row">
                <button type="button" className="btn" onClick={() => openProject(store)} disabled={busy}>Open</button>
                <button type="button" className="chip" disabled={busy} onClick={() => void run(async () => {
                  await api("/api/shopify/" + store.shop + "/disconnect", { method: "POST" });
                  await reload();
                })}>Disconnect</button>
              </div>
            </div>
            {store.embed_on === false && store.turn_on_url && <p className="connect-note"><a href={store.turn_on_url} target="_blank" rel="noreferrer">Switch Twig on in your theme</a>, then click Save.</p>}
            {store.has_password ? <p className="connect-note">Store password saved.</p> : askPassword[store.shop] ? (
              <form className="connect-actions-row" onSubmit={(event) => {
                event.preventDefault();
                void run(async () => {
                  await api("/api/shopify/" + store.shop + "/password", {
                    method: "POST", body: JSON.stringify({ password: passwords[store.shop] ?? "" }),
                  });
                  setPasswords((current) => ({ ...current, [store.shop]: "" }));
                  await reload();
                });
              }}>
                <label htmlFor={"password-" + store.shop}>Store password</label>
                <input id={"password-" + store.shop} className="connect-field" type="password" value={passwords[store.shop] ?? ""}
                  onChange={(event) => setPasswords((current) => ({ ...current, [store.shop]: event.target.value }))} />
                <button type="submit" className="chip" disabled={busy || !(passwords[store.shop] ?? "").trim()}>Save</button>
              </form>
            ) : <button type="button" className="chip" onClick={() => setAskPassword((current) => ({ ...current, [store.shop]: true }))}>Store asks visitors for a password?</button>}
          </div>
        ))}
      </section>}
      {error && <p className="notice" role="status">{error}</p>}
    </ConnectionFrame>
  );
}

function WordPressConnection({ detail }: View) {
  const { status, reload } = useStatus<WordPressStatus>("wordpress");
  const { busy, error, run } = useMutation();
  const sites = status?.sites ?? [];
  return (
    <ConnectionFrame id="wordpress" detail={detail} state={connectionState(status, sites.length > 0)}
      action={status?.configured ? { href: "/api/wordpress/plugin.zip" } : undefined}>
      {status?.configured && <section className="connector-setup">
        <h2>Connect your site</h2>
        <p>Download the plugin with Connect WordPress. Upload and activate it in WordPress, then go to <strong>Settings → Twigs</strong> and select <strong>Connect to Twigs</strong>.</p>
      </section>}
      {sites.length > 0 && <section className="connector-setup">
        <h2>Connected sites</h2>
        {sites.map((site) => (
          <div key={site.site} className="connect-store">
            <strong>{site.name || site.site}</strong>
            <div className="connect-actions-row">
              {site.project && <Link className="btn" href={"/home/" + site.project}>Open</Link>}
              <button type="button" className="chip" disabled={busy} onClick={() => void run(async () => {
                await api("/api/wordpress/disconnect", { method: "POST", body: JSON.stringify({ site: site.site }) });
                await reload();
              })}>Disconnect</button>
            </div>
          </div>
        ))}
      </section>}
      {error && <p className="notice" role="status">{error}</p>}
    </ConnectionFrame>
  );
}

const views: Record<ConnectorId, ComponentType<View>> = {
  github: (props) => <OAuthConnection {...props} id="github" />,
  whatsapp: WhatsAppConnection,
  slack: (props) => <OAuthConnection {...props} id="slack" />,
  discord: (props) => <OAuthConnection {...props} id="discord" />,
  shopify: ShopifyConnection,
  wordpress: WordPressConnection,
  flagsmith: (props) => <ConnectionFrame {...props} id="flagsmith" state="Managed" />,
  vercel: (props) => <OAuthConnection {...props} id="vercel" />,
};

export function Connections() {
  const [query, setQuery] = useState("");
  const search = query.trim().toLowerCase();
  const results = connectorIds.filter((id) => (connectors[id].name + " " + connectors[id].summary).toLowerCase().includes(search));
  return (
    <>
      <header className="connector-heading">
        <div>
          <h1>Connections</h1>
          <p>Connect your website, code, and messaging apps to Twig.</p>
        </div>
        <label className="connector-search">
          <Glyph name="search" />
          <span className="sr-only">Search connections</span>
          <input type="search" placeholder="Search connections" value={query} onChange={(event) => setQuery(event.target.value)} />
        </label>
      </header>
      <section aria-labelledby="quick-connection" className="connector-catalog">
        <h2 id="quick-connection">Quick connection</h2>
        {results.length ? <ul className="connector-grid">
          {results.map((id) => {
            const View = views[id];
            return <View key={id} />;
          })}
        </ul> : <p className="connector-empty" role="status">No connections match “{query.trim()}”.</p>}
      </section>
    </>
  );
}

export function ConnectionDetail({ connector }: { connector: ConnectorId }) {
  const View = views[connector];
  return (
    <>
      <nav aria-label="Breadcrumb" className="connector-breadcrumb">
        <Link href="/connect"><Glyph name="back" />Connections</Link>
        <span aria-hidden="true">/</span>
        <span aria-current="page">{connectors[connector].name}</span>
      </nav>
      <View detail />
    </>
  );
}

export function ConnectionNotice() {
  const params = useSearchParams();
  for (const id of ["slack", "discord", "shopify", "wordpress"] as const) {
    const result = params.get(id);
    if (!result) continue;
    const name = connectors[id].name;
    if (result === "connected") {
      return <p className="notice ok" role="status">{name} is connected. <Link href={"/connect/" + id}>View connection</Link></p>;
    }
    const errors: Record<string, string> = {
      denied: "Approval was declined.",
      expired: "This connection request expired. Try again.",
      failed: "The connection couldn’t be completed. Try again.",
      unconfigured: "This connection is unavailable on this server.",
    };
    if (Object.hasOwn(errors, result)) return <p className="notice" role="status">{name}. {errors[result]}</p>;
  }
  return null;
}
