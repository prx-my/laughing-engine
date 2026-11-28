"use client";

import { useEffect, useState } from "react";
import { api, type GitHubStatus } from "@/lib/api";

// Connections, one row each (after recruit's /connect). Only GitHub is connectable today;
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
              ? `Connected as @${gh.login}. The agent opens branches in your repos as you.`
              : gh?.expired
                ? `@${gh.login}'s access expired. Connect again to keep working.`
                : "Pick the repos you want to test changes on. The agent works on branches, never on main."}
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
      <li className="connect-item">
        <div>
          <strong>Flagsmith</strong>
          <span className="connect-note">Handled for you: experiments run in the team&apos;s Flagsmith, so you don&apos;t need an account.</span>
        </div>
        <span className="connect-state on">Managed</span>
      </li>
      <li className="connect-item">
        <div>
          <strong>Vercel</strong>
          <span className="connect-note">Preview links for your own repos come with the Vercel connection, next on the plan.</span>
        </div>
        <span className="connect-state">Not yet</span>
      </li>
    </ul>
  );
}
