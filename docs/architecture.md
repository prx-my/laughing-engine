# Architecture

## Runtime

```text
internet ─▶ Cloudflare ─▶ cloudflared (container) ─▶ app container on the VPS
                                                     ├─ Next :3000   apps/web — pages; forwards /auth/* and /api/* to the API
                                                     ├─ FastAPI :8000 apps/api — sign-in, connections, projects, chats,
                                                     │                 our MCP tools (/mcp), webhooks (/api/webhooks/*), watcher
                                                     └─ opencode :4097 the agent, localhost only, password-protected
```

- **Live:** https://twig.vertexfold.com. One container (`deploy/Dockerfile`, `deploy/start.sh`) plus cloudflared (`deploy/compose.yaml`); no host ports are opened.
- **Cloudflare (zone `vertexfold.com`, set in the dashboard, not in code):** HTTPS forced, TLS 1.2 minimum, SSL Full (strict), browser cache "respect existing headers". One rate-limit rule: more than 100 requests in 10 s from one IP to `/api/*` or `/auth/*` is blocked for 10 s; `/api/webhooks/*` and `/api/shopify/webhooks` are left out so Meta, Slack, Discord and Shopify never hit it. Security headers (HSTS, nosniff, frame and referrer policy) come from `apps/web/next.config.ts`, so they're on what Next serves; `/api/*` and `/auth/*` answers come straight from FastAPI without them (HSTS still covers the whole host).
- **Visit stats:** Umami (`umami` + `umami-db` in the same compose file), dashboard at https://stats.vertexfold.com; the site sends page views and clicks through `/_t/*`. See [stats.md](stats.md).
- **Volumes:** `data` (SQLite, screenshots, dev-server logs), `workspaces` (clones and chat folders), `opencode` (the agent's login and sessions), `umami-db` (visit stats). The repo-root `.env` is mounted read-only.
- **Deploys:** every push to `main` → CI (API tests, web build) → `deploy/deploy.sh` on the VPS over SSH (pull, rebuild, wait for `/health`).
- Nobody installs anything to use the app; everyone shares the one opencode and its model key.

## Data

```text
workspace (your email)
  ├─ connections: GitHub · Vercel · Shopify stores · WordPress sites · WhatsApp number
  └─ projects (one per repo, store or site)
       ├─ Flagsmith environment (inside the team's one Flagsmith project)
       └─ chats: opencode session · folder · branch le/<id> · status · live link · its test
```

SQLite at `apps/api/data/app.db`. Conversations stay in opencode's own store.

## Chats, folders and tools

```text
<WORKSPACES_DIR>/<project>/               the project's base (clone, or the live theme) → "before"
<WORKSPACES_DIR>/chats/<project>/<chat>/  a git worktree on le/<chat>                 → "after"

opencode session (location = the chat folder)
   └─ MCP "laughing-engine" registered for that folder, header x-le-chat=<chat>
        ├─ show_preview → dev servers (or a theme copy) → screenshots → preview card
        ├─ publish      → push le/<chat> (or write the live theme) → live card
        └─ setup / start / simulate / results / ship → Flagsmith → test cards
```

- A new chat refreshes the base, adds a worktree and branch, starts a session there, registers our tools for that folder, sets our instructions and sends the first message. Registration and instructions are repeated before every message (opencode keeps them in memory).
- **Watcher** (`apps/api/watcher.py`): every 15 s it refreshes running tests (when Flagsmith allows) and published branches' live links, saves them, and pushes `le.results` / `le.live` down each chat's event stream, merged with opencode's events.
- **WhatsApp** (`apps/api/conversation.py`) drives the same chats: messages start or continue a chat; previews, live links, questions and results come back as WhatsApp messages and buttons.
- With Vercel connected, the live link is the branch's newest deployment, read from Vercel's API (its stable branch address). Without it, it comes from what the repo's host reports to GitHub (deployments, or Vercel's commit status → its branch address, checked before use).

## GitHub

- **Connect:** `/auth/github` → GitHub consent (`repo read:user`) → `/auth/github/callback`. Its redirect URIs list `<each PUBLIC_URL>/auth/github/callback`.
- **Tokens:** encrypted, refreshed when they expire; a token GitHub cancelled is caught before git uses it. Disconnect revokes only its own token.
- **Git as you:** the token reaches git as an `Authorization` header through `GIT_CONFIG_*` environment variables — never in a URL, `.git/config` or a command line.
