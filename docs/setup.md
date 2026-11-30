# Setup

## Use the live app

Open **https://twig.vertexfold.com** and sign in with Google.

- Sign-in: if `ALLOWED_EMAILS` (in the VPS's `.env`) is empty, any verified Google account can sign in; otherwise only the listed emails.
- While Google's consent screen is in Testing mode, your email must also be a **Test user** (Google Cloud → Google Auth Platform → Audience).

## Work on the web app against the live server (no keys)

For changes to `apps/web` only: your laptop runs the web app, the live server does the rest.

1. Install Node 24 and pnpm 10, then `pnpm install` in the repo root.
2. ```bash
   cd apps/web && API_URL=https://twig.vertexfold.com pnpm dev
   ```
3. Open **http://localhost:3000** (port must be 3000) and sign in with Google.

It's the real data: your projects and chats on the live server. Connect GitHub, Shopify or WordPress on https://twig.vertexfold.com (their callbacks use the live address).

## Run everything locally (API or agent changes)

**Once:**
1. Install Node 24, pnpm 10, [uv](https://docs.astral.sh/uv/), git.
2. Install opencode v2.3.0 and log in to its model provider (the Go plan by default).
3. Put the team `.env` in the repo root (git-ignored; `.env.example` lists every key).
4. `pnpm install`

**Every time:** `pnpm dev` from the repo root:

| App | Port | What |
|---|---|---|
| `apps/web` | 3000 | the site — http://localhost:3000 |
| `apps/api` | 8000 | FastAPI: sign-in, connections, projects, chats, tools, watcher |
| `apps/opencode` | 4097 | `opencode serve`, localhost only, its own config folder |

- Local data (chats, tests) is separate from the live server's.
- A laptop `.env` may not carry every key the VPS has (e.g. Shopify, WhatsApp); those connections then only work on the live app.
- Google and GitHub accept `http://localhost:3000/.../callback` as well as the live address.
- **Tests:** `cd apps/api && uv run pytest` · web: `pnpm --filter web build`.

## Deploy

Push to `main`. CI runs the API tests and the web build, then deploys to the VPS (`deploy/deploy.sh`: pull, rebuild the container, wait until `/health` answers). By hand on the VPS: `deploy/deploy.sh`. Agent commands against the app's opencode: `deploy/opencode.sh`.

The VPS's `.env` must have every key in `.env.example` that its features need — including `FLAGSMITH_PROJECT_ID` (tests are off without it) and, for Connect Vercel, `VERCEL_CLIENT_ID` / `VERCEL_CLIENT_SECRET` / `VERCEL_INTEGRATION_SLUG`. Visit stats need `UMAMI_DB_PASSWORD` and `UMAMI_APP_SECRET` (compose won't start without them; [stats.md](stats.md)).

## Gotchas

- **Live chat progress needs `compress: false`** in `apps/web/next.config.ts` (gzip holds back the event stream).
- **Next's type check complains about missing `PageProps`** after pages move: run `npx next typegen` in `apps/web` first (the build does this itself).
- **Edits inside OneDrive** sometimes don't trigger hot reload; restart the server if a change doesn't show.
- **opencode not found:** set `OPENCODE_BIN` in `.env`.
- **Port 4097 busy:** another `opencode serve` is running; stop it or change `OPENCODE_URL`.
- **Old laptop sharing:** `pnpm tunnel` (opencode.medhanshk.me) predates the VPS and isn't used any more.
