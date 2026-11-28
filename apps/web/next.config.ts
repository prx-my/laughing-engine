import type { NextConfig } from "next";

// One shared .env at the repo root for the whole team (git-ignored).
try {
  process.loadEnvFile("../../.env");
} catch {
  // no .env: fall back to defaults below
}

// The browser only ever talks to Next. Auth and API calls are forwarded to
// FastAPI so the session cookie stays on one origin.
const API = process.env.API_URL ?? "http://127.0.0.1:8000";

// The shared tunnel address(es) from PUBLIC_URL, so the dev server serves its assets there too.
const sharedHosts = (process.env.PUBLIC_URL ?? "")
  .split(",")
  .map((u) => u.trim().replace(/^https?:\/\//, "").replace(/\/$/, ""))
  .filter((h) => h && !h.startsWith("localhost"));

const nextConfig: NextConfig = {
  cacheComponents: true,
  allowedDevOrigins: sharedHosts,
  partialPrefetching: true,
  // gzip holds back the chat's event stream until it closes, so live progress never shows.
  compress: false,
  async rewrites() {
    return [
      { source: "/auth/:path*", destination: `${API}/auth/:path*` },
      { source: "/api/:path*", destination: `${API}/api/:path*` },
    ];
  },
};

export default nextConfig;
