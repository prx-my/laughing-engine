# Visit stats

How we count visits to twig.vertexfold.com, like Vercel Analytics: visitors, pages, where people come from, devices, countries, every click, and page speed. Set up 2026-11-30. Since 2026-12-02 Twig reports to a **shared Umami** that counts every site on the VPS, so it's no longer in this repo.

## Where to look

- **Dashboard:** https://stats.prxmy.in, user `admin`, then pick **twig.vertexfold.com** at the top. The password is `UMAMI_ADMIN_PASSWORD` in the VPS's repo-root `.env` (unchanged).
- The old address https://stats.vertexfold.com redirects there (a Cloudflare redirect rule), including the path, so old dashboard links still open the same page.
- **What it shows:** visitors, visits, page views, bounce rate and visit time over any date range; top pages, entry and exit pages; referrers and UTM campaigns; browsers, operating systems, devices and screen sizes; countries, regions and cities; a live view; each visitor's session path; every click (Events); where on each page people click (Heatmaps); page speed (Performance: LCP, INP, CLS, FCP, TTFB); and JavaScript errors (Errors).
- All history since 2026-11-30 was copied over when it moved.

## How it works

```text
visitor ─▶ Cloudflare ─┬─▶ tunnel ─▶ app (Next :3000)          pages, as before
                       └─▶ Worker "stats-tag" (route twig.vertexfold.com/_t/*)
                              ├─ /_t/s.js      → stats.prxmy.in/script.js     the tracker
                              ├─ /_t/api/send  → stats.prxmy.in/api/send      page views, clicks, speed, errors
                              └─ /_t/r.js, /_t/api/record                      heatmaps (click positions)
you ─────▶ stats.prxmy.in (Umami 3.5.0 on the same VPS, outside this repo)
```

- **Umami** runs on the same VPS, in Coolify (project "Stats"), with its own Postgres and a nightly backup. It's set up and documented outside this repo, in the VPS owner's `~/docs/15-visit-stats.md`.
- **First-party:** the tracker and its events still go through Twig's own address (`/_t/*`). A Cloudflare Worker on `twig.vertexfold.com/_t/*` answers those requests before they reach the tunnel. It passes the visitor's IP on in a header, and Umami looks up country, region and city from it (GeoLite2). Ad blockers that block analytics domains leave it alone.
- **Fallback:** the `/_t/*` rewrites in `apps/web/next.config.ts` now point at `https://stats.prxmy.in` (or `UMAMI_URL`). They're only used if the Worker is removed. Stats then still arrive, but every visitor shows the VPS's location.
- **Tracker:** `apps/web/app/visit-stats.tsx` in the root layout, production builds only, and only counted on `twig.vertexfold.com` (`data-domains`), so `pnpm dev` on a laptop never counts. Page speed and errors are on.
- **Every click:** `apps/web/app/click-stats.tsx` listens for clicks on any link, button or other clickable element and sends an event named after what it says ("Continue with Google", "Start the test"), with `page`, `element` and, for links, `to`. Emails and phone numbers in a label are replaced before sending. Give an element a fixed name with `data-track="…"`; lists of projects, chats and repos do ("Open project", "Open chat", "Pick repo"), so their names don't each become an event.
- **Heatmaps:** `/_t/r.js` (Umami's `recorder.js`, ~190 KB, loaded 3 s after the page loads by `apps/web/app/heatmap-loader.tsx`) sends click positions for every visit. Switched on in Umami's website settings (`replayConfig`: heatmaps on at sample rate 1, session replays off). Replays would record the screen, which on signed-in pages includes emails, repos and chats; if you turn them on, use the strict mask level.
- **No cookies** and nothing stored in the visitor's browser; names and emails are never sent. The privacy page says what is counted.
- **Website ID** `190f876e-5809-4ef1-b90e-71cb90e0cc80` (in `visit-stats.tsx`; not a secret). It didn't change in the move.

## Changing it

- **Stop counting a page or element:** add it to an exclusion in `click-stats.tsx`, or remove `<VisitStats />` from `app/layout.tsx` to stop everything.
- **Don't count your own visits:** in your browser's console on twig.vertexfold.com run `localStorage.setItem("umami.disabled", 1)`.
- **Umami itself** (upgrades, users, backups) is managed outside this repo; see the VPS owner's `~/docs/15-visit-stats.md`.

## History

- 2026-11-30: Umami ran inside this repo (`umami` and `umami-db` in `deploy/compose.yaml`, dashboard at stats.vertexfold.com through the tunnel).
- 2026-12-02: moved to the shared Umami at stats.prxmy.in, data copied over, and the two services removed from compose. Their old data volume `twigs_umami-db` is left on the VPS, unused (`docker volume rm twigs_umami-db` deletes it). The `.env` keys `UMAMI_DB_PASSWORD` and `UMAMI_APP_SECRET` are no longer used.
