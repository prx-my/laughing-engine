# Resume here

Last updated **2026-11-29**. Read this first, then [plan.md](plan.md).

## Where we are

- **Live at https://twig.vertexfold.com** (VPS, one container + cloudflared). Every push to `main` is tested and deployed.
- **The whole loop works from the chat:** ask → edits on the chat's own branch → before/after screenshots → tweak → "looks good, publish it" → live link → test in Flagsmith (flag, metric, 50/50) → simulated visitors → results card → "ship it". Proven on `signup-demo` locally: 800 visitors, new version 15.1% vs 9.0%, 98% chance to win, +67%.
- **Connections:** GitHub, Shopify, WordPress, WhatsApp built ([connectors.md](connectors.md)). Vercel not built.
- **Web UI:** Twig's design language and layout are in; many screens and details are still missing.

## Next, in order

1. **Verify Gate 2's clean-up on the live app:** after `ship_winner`, the agent removes the losing version, previews and publishes. Locally this failed once: the first preview after moving workspaces raced an unfinished `pnpm install`. Fixed (install counts as done only when the package manager's completion file exists; dev servers get 5 minutes to start), not yet re-run.
2. **Connect Vercel** (Integration slug `twig-bot`; keys in `.env` as `VERCEL_CLIENT_ID` / `VERCEL_CLIENT_SECRET` / `VERCEL_INTEGRATION_SLUG`). Install link: `https://vercel.com/integrations/twig-bot/new`; the redirect URL must be `https://twig.vertexfold.com/auth/vercel/callback`. Build: callback (exchange `code` at `POST https://api.vercel.com/v2/oauth/access_token`), store the token encrypted per workspace, create a Vercel project when a repo is added (`POST /v11/projects` with `gitRepository`), read each branch's preview URL from Vercel's API, Connections row. The `.env.example` Vercel block is ready to commit with it.
3. **Results dashboard** per project (greyed out until a test has data; Export to PDF).
4. **Fill in the web UI** within the design language.
5. **Submission:** README setup + Flagsmith usage, demo video.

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
