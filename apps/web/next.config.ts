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
// Visit stats (the shared Umami at stats.prxmy.in, docs/stats.md). On twig.vertexfold.com a
// Cloudflare Worker answers /_t/* before it reaches this app and passes the visitor's IP on.
// The rewrites below are only a fallback for when that Worker is gone: stats still arrive, but
// every visitor then shows the VPS's location.
const UMAMI = process.env.UMAMI_URL ?? "https://stats.prxmy.in";
const dashboardRoutes = ["/project/:path*", "/organisation/:path*"];

// The shared tunnel address(es) from PUBLIC_URL, so the dev server serves its assets there too.
const sharedHosts = (process.env.PUBLIC_URL ?? "")
  .split(",")
  .map((u) => u.trim().replace(/^https?:\/\//, "").replace(/\/$/, ""))
  .filter((h) => h && !h.startsWith("localhost"));

const nextConfig: NextConfig = {
  devIndicators: false,
  cacheComponents: true,
  allowedDevOrigins: sharedHosts,
  partialPrefetching: true,
  // gzip holds back the chat's event stream until it closes, so live progress never shows.
  compress: false,
  poweredByHeader: false,
  // In dev, chunk names stay the same when their content changes. Cloudflare (the shared
  // tunnel) turns `no-cache` into a 4-hour browser cache, so teammates kept old CSS.
  // `no-store` is passed through as is. Production chunks are content-hashed, so leave them.
  async headers() {
    const security = [
      { key: "X-Content-Type-Options", value: "nosniff" },
      // SAMEORIGIN, not DENY: the activity card frames Flagsmith's dashboard from this same origin
      { key: "X-Frame-Options", value: "SAMEORIGIN" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
    ];
    if (process.env.NODE_ENV === "production") {
      security.push({ key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" });
    }
    const headers = [
      { source: "/:path*", headers: security },
      ...dashboardRoutes.map((source) => ({
        source,
        headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }],
      })),
    ];
    if (process.env.NODE_ENV !== "production") {
      headers.push({ source: "/_next/:path*", headers: [{ key: "Cache-Control", value: "no-store" }] });
    }
    return headers;
  },
  // Project pages moved from /p/... to /home/...; links already shared (chat links, WhatsApp
  // messages, bookmarks) still land in the right place.
  async redirects() {
    return [{ source: "/p/:path*", destination: "/home/:path*", permanent: true }];
  },
  async rewrites() {
    return [
      { source: "/auth/:path*", destination: `${API}/auth/:path*` },
      { source: "/api/:path*", destination: `${API}/api/:path*` },
      // only the trackers and their endpoints; the dashboard is at stats.prxmy.in
      { source: "/_t/s.js", destination: `${UMAMI}/script.js` },
      { source: "/_t/api/send", destination: `${UMAMI}/api/send` },
      { source: "/_t/r.js", destination: `${UMAMI}/recorder.js` },
      { source: "/_t/api/record", destination: `${UMAMI}/api/record` },
      { source: "/_t/api/websites/:id/recorder", destination: `${UMAMI}/api/websites/:id/recorder` },
      // Flagsmith's own dashboard, read-only for shared links: its pages and files (the API serves them)
      ...[...dashboardRoutes, "/static/:path*", "/config/:path*", "/version", "/_backend_version"]
        .map((source) => ({ source, destination: `${API}${source}` })),
    ];
  },
};

export default nextConfig;
