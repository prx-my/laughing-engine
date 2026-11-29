"use client";

import { useSearchParams } from "next/navigation";

// The API sends people back with ?github=<result> after the GitHub popup.
const MESSAGES: Record<string, { text: string; ok?: boolean }> = {
  connected: { text: "GitHub is connected.", ok: true },
  denied: { text: "GitHub access was not granted." },
  expired: { text: "That GitHub sign-in timed out. Try again." },
  failed: { text: "GitHub could not be connected. Try again." },
  unconfigured: { text: "GitHub isn't set up on this server yet (GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET)." },
};

// ...and with ?vercel=<result> after installing the Twig Bot integration on Vercel.
const VERCEL: Record<string, { text: string; ok?: boolean }> = {
  connected: { text: "Vercel is connected. Every change now gets its own live version on your Vercel.", ok: true },
  denied: { text: "Vercel access was not granted." },
  expired: { text: "That Vercel connection timed out. Try again." },
  failed: { text: "Vercel could not be connected. Try again." },
  unconfigured: { text: "Vercel isn't set up on this server yet (VERCEL_CLIENT_ID / VERCEL_CLIENT_SECRET / VERCEL_INTEGRATION_SLUG)." },
};

export function GitHubNotice() {
  const params = useSearchParams();
  const gh = params.get("github");
  const vc = params.get("vercel");
  const m = gh ? MESSAGES[gh] : vc ? VERCEL[vc] : null;
  if (!m) return null;
  return (
    <p role="status" className={m.ok ? "notice ok" : "notice"}>
      {m.text}
    </p>
  );
}
