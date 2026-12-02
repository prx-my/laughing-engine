# Resume here

Last updated **2026-12-02**. Read this first, then [plan.md](plan.md).

**2026-12-02: visit stats moved.** Twig now reports to the shared Umami at https://stats.prxmy.in (same `admin` login, history kept); stats.vertexfold.com redirects there, and the `umami` / `umami-db` services are gone from `deploy/compose.yaml`. Details: [stats.md](stats.md).

**2026-11-30: visit stats.** Umami 3.5.0 runs next to the app (`deploy/compose.yaml`); dashboard at https://stats.vertexfold.com (user `admin`, password `UMAMI_ADMIN_PASSWORD` in the VPS `.env`). The site counts page views, every click, page speed and JavaScript errors through `/_t/*`. Details: [stats.md](stats.md).

## Where we are

- **Live at https://twig.vertexfold.com** (VPS, one container + cloudflared). Every push to `main` is tested and deployed.
- **Verified live (2026-11-29, chat `shorter-signup-form-fields-20bb76fb` on `signup-demo`):** ask → edit → before/after preview → the agent asks what to measure (multi-select: it offered Signups, Started the form, Form errors) → test set up with Signups as the goal and Form errors as a watch-out (less is better) → "put it live" → live link on Vercel → test running → first round of 100 simulated visitors.
- **Built, not yet verified live:** rounds 2–4 (sent by the watcher) and the charts filling in; questions about results in the chat (`explain_results` + number check); "ship it" → clean-up → publish; Export to PDF.
- **Connections:** GitHub, Shopify, WordPress, WhatsApp built ([connectors.md](connectors.md)). **Vercel built** (`apps/api/vercel.py`, unit-tested) but not live: the VPS `.env` lacks the `VERCEL_*` keys.
- **What a person sees** goes through one allowlist boundary, `apps/api/present.py` (no paths, commands, keys, reasoning or raw errors; leak test in CI).
- **Web UI:** in Twig's design language. Cosmetic polish is handed to the UI side; this track is functionality.

## Update, later on 2026-11-29 (read this first)

- **Core loop verified live end to end** in chat `shorter-signup-form-fields-20bb76fb`: rounds of visitors, results, grounded answers ("how much did signups go up?", "is it better on phones?" → "the test can't tell"), "ship it" → losing version and flag check removed (checked on the branch) → preview → publish.
- **Connect Vercel verified live:** connected, `signup-demo` linked to its existing Vercel project. Twig Bot's ~1-hour tokens renew automatically (client_credentials + installation id).
- **Built since:** time-to-clear estimate, money per 1,000 visitors (per month only with real traffic), `send_report` → PDF, safe retry of starting a test, dev servers capped at 4 and stopped when idle.
- **Also verified live** in chat `three-plan-pricing-page-4a0e7038` (priced page; the agent offered a money metric with `$`): "send me a report" → report card → `report.pdf` (real PDF, 42 KB); "ship it" → clean-up published, Vercel built the shipped commit (READY) and the chat's live link is that branch's Vercel address. **Core architecture done.**
- Open, small: money per month is shown only for real traffic (user will revisit); Vercel returned no team name (`account: null`), so Connections says "your Vercel account".
- Next: submission (README setup + Flagsmith usage, demo video). UI polish and WhatsApp are with other people.

## Next, in order (before the update above)

1. **Finish the live run** in the chat above: confirm rounds 2–4 arrive and numbers/charts update (`/home/signup-demo/results`), ask results questions in the chat ("how much did signups go up?", "why did form errors change?", "how is it on mobile?") and check the replies pass the number check, then "ship it" and check the agent removes the losing version, previews and publishes. Its preview of the new version was blank: the agent's code waited for Flagsmith before drawing the form. The wiring instruction now says to show the named version at once (commit with this doc); a new test picks it up.
2. **Connect Vercel live:** add `VERCEL_CLIENT_ID` / `VERCEL_CLIENT_SECRET` / `VERCEL_INTEGRATION_SLUG` to the VPS `.env` and redeploy; in the Integrations Console set the redirect `https://twig.vertexfold.com/auth/vercel/callback` and Projects (read/write) + Deployments (read). Then Connections → Connect Vercel → check `signup-demo` gets its Vercel project and a chat's live link comes from Vercel.
3. **Submission:** README setup + Flagsmith usage, demo video.
4. Not built (README's later layers): "about N more days", money per month, invoice, report over WhatsApp.

## Rules we agreed (also in memory)

- **One workspace per email:** projects (one repo, store or site each), chats inside projects. No organisations or teams.
- **Agent-driven, not hardcoded.** opencode decides; we give it tools and draw their results.
- **Repo-agnostic.** Nothing tied to `signup-demo`.
- **No time pressure, no production-safety detours** (it's a hackathon project).
- **Ship by pushing to `main`** (CI then deploys to the VPS).
- **Never add Claude as co-author** in any commit or PR.

## How the pieces fit

| Piece | Where |
|---|---|
| Projects, chats, events stream | `apps/api/chat.py` |
| Change tools + agent instructions | `apps/api/tools.py` |
| Test tools, results summary | `apps/api/experiment_tools.py`, `flagsmith_client.py` |
| MCP endpoint | `apps/api/mcp_server.py` |
| Folders, dev servers, screenshots | `apps/api/workspace.py`, `shoot.py` |
| Watcher + in-process event bus | `apps/api/watcher.py` |
| WhatsApp brain / Shopify / WordPress | `apps/api/conversation.py`, `shopify.py`, `wordpress.py`, `sites.py` |
| Web: chat, cards, rail, questions | `apps/web/components/` (`chat.tsx`, `cards.tsx`, `test-cards.tsx`, `question.tsx`, `stage-rail.tsx`, `rail.tsx`) |
| Deploy | `deploy/`, `.github/workflows/ci.yml` |

## Things learned the hard way

- opencode must use its **own config** (`XDG_CONFIG_HOME` → `apps/opencode/config/`), or it loads the host's personal MCP servers.
- MCP registration is per folder: `?location[directory]=…`; set `codemode:false` or tools get wrapped in `execute`.
- Chat folders must live **outside the repo**: the agent otherwise reads the app's code and `.env`, and pnpm treats a clone as part of this workspace.
- **Vercel reports through commit statuses, not GitHub deployments**, and links its dashboard. We build `<project>-git-<branch>-<team>.vercel.app` and check it loads; the label must fit 63 characters, so branches stay `le/<id>`.
- **Flagsmith:** free plan = one project (environments per app project instead); results recalculate at most every 5 minutes (429 otherwise) — wait ~45 s after sending visitors, and time refreshes from Flagsmith's own `refresh_requested_at`; variation bodies need `"feature"`.
- A tool's returned field named `status` overwrites the card's own status — use other names.
- An empty update in `db.update_chat` once broke sending; there's a test for it now.
- Next gzip holds back event streams (`compress: false`); Cloudflare caches dev CSS unless sent `no-store`.

- **Addresses:** project pages live under `/home/<project>` (chats `/home/<project>/<chat>`, results `/home/<project>/results`); old `/p/...` links redirect there.
