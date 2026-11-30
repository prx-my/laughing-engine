# Visit stats

How we count visits to twig.vertexfold.com, like Vercel Analytics: visitors, pages, where people come from, devices, countries, every click, and page speed. Set up 2026-11-30.

## Where to look

- **Dashboard:** https://stats.vertexfold.com, user `admin`. The password is `UMAMI_ADMIN_PASSWORD` in the VPS's repo-root `.env`.
- **What it shows:** visitors, visits, page views, bounce rate and visit time over any date range; top pages, entry and exit pages; referrers and UTM campaigns; browsers, operating systems, devices and screen sizes; countries, regions and cities; a live view; each visitor's session path; every click (Events); where on each page people click (Heatmaps); page speed (Performance: LCP, INP, CLS, FCP, TTFB); and JavaScript errors (Errors).

## How it works

```text
visitor ─▶ Cloudflare ─▶ tunnel ─▶ app (Next :3000)
                                      ├─ /_t/s.js      → umami:3000/script.js   the tracker
                                      ├─ /_t/api/send  → umami:3000/api/send    page views, clicks, speed, errors
                                      └─ /_t/r.js, /_t/api/record              heatmaps (click positions)
you ─────▶ Cloudflare ─▶ tunnel ─▶ umami:3000  (stats.vertexfold.com, the dashboard)
                                      └─ umami-db (Postgres 17, volume umami-db)
```

- **Umami 3.5.0**, open source and self-hosted, in `deploy/compose.yaml` next to the app (services `umami` and `umami-db`). Its secrets are `UMAMI_DB_PASSWORD` and `UMAMI_APP_SECRET` in `.env`.
- **First-party:** the tracker and its events go through Twig's own address (`/_t/*` rewrites in `apps/web/next.config.ts`; `proxy.ts` lets them through without sign-in). Ad blockers that block analytics domains leave it alone, and Umami gets the visitor's IP from Cloudflare's `cf-connecting-ip`. It looks up country, region and city in its bundled GeoLite2 City database (`SKIP_LOCATION_HEADERS`, because Cloudflare's own headers carry only the country on this plan).
- **Tracker:** `apps/web/app/visit-stats.tsx` in the root layout, production builds only, and only counted on `twig.vertexfold.com` (`data-domains`), so `pnpm dev` on a laptop never counts. Page speed and errors are on.
- **Every click:** `apps/web/app/click-stats.tsx` listens for clicks on any link, button or other clickable element and sends an event named after what it says ("Continue with Google", "Start the test"), with `page`, `element` and, for links, `to`. Emails and phone numbers in a label are replaced before sending. Give an element a fixed name with `data-track="…"`; lists of projects, chats and repos do ("Open project", "Open chat", "Pick repo"), so their names don't each become an event.
- **Heatmaps:** `/_t/r.js` (Umami's `recorder.js`, ~190 KB, loaded 3 s after the page loads by `apps/web/app/heatmap-loader.tsx`) sends click positions for every visit. Switched on in Umami's website settings (`replayConfig`: heatmaps on at sample rate 1, session replays off). Replays would record the screen, which on signed-in pages includes emails, repos and chats; if you turn them on, use the strict mask level.
- **No cookies** and nothing stored in the visitor's browser; names and emails are never sent. The privacy page says what is counted.
- **Website ID** `190f876e-5809-4ef1-b90e-71cb90e0cc80` (in `visit-stats.tsx`; not a secret).
- **Routing:** the tunnel `twigs` (managed in Cloudflare) sends `stats.vertexfold.com` to `http://umami:3000`; DNS `stats` is a proxied CNAME to the tunnel.

## Changing it

- **Upgrade Umami:** change the image tag in `deploy/compose.yaml` and push; it migrates its database on start.
- **Stop counting a page or element:** add it to an exclusion in `click-stats.tsx`, or remove `<VisitStats />` from `app/layout.tsx` to stop everything.
- **Don't count your own visits:** in your browser's console on twig.vertexfold.com run `localStorage.setItem("umami.disabled", 1)`.
