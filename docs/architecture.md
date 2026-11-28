# Architecture

## Now

```text
Browser (anyone on ALLOWED_EMAILS)
   │  Google sign-in
   ▼
Next.js :3000  ──/auth, /api──►  FastAPI :8000          one of each per machine
                                   │  Basic auth, localhost only
                                   ▼
                                 opencode serve :4097   one per machine, one model key
                                   │
                                   ▼
                                 .workspaces/<project>  one clone per project
```

- **Nobody installs opencode to use the app.** Everyone signed in shares the one opencode server and its model key.
- **Different email = different chat, and your own repos.** Each person has their own opencode session per project, and repos they connect are theirs alone. The seeded project is shared, so its `.workspaces/<project>` folder is still shared until runs get their own worktrees.
- **State:** SQLite at `apps/api/data/app.db` (projects, user → session, `project_state`). Conversations are in opencode's own store.
- **Live progress:** one event stream per open chat, filtered to that user's session.

## GitHub

- **Connect:** `/auth/github` → GitHub consent (scopes `repo read:user`) → `/auth/github/callback`. One OAuth App; its redirect URIs list `<each PUBLIC_URL>/auth/github/callback`.
- **Tokens:** stored in SQLite encrypted with `TOKEN_ENCRYPTION_KEY` (Fernet). The app issues 8-hour tokens plus a refresh token; we refresh before expiry. Changing the key disconnects everyone.
- **Disconnect:** deletes the tokens and revokes the app's grant on GitHub.
- **Projects:** "New project" lists the user's repos (push access required) and makes one project per repo. You see the seeded projects plus your own.
- **Git as the user:** the token goes to git as an `Authorization` header through `GIT_CONFIG_*` environment variables — never in a URL, `.git/config` or a command line.

## Next: chats, folders and tools (in progress)

```text
.workspaces/<project>/               the project's clone, at origin's default branch  → "before"
.workspaces/chats/<project>/<chat>/  a worktree on branch le/<chat>                  → "after"

opencode session (location = the chat folder)
   └─ MCP "laughing-engine" registered for that folder, header x-le-chat=<chat>
        ├─ show_preview → dev servers → screenshots → preview card
        └─ publish      → commit as the user → push → deployment URL → live card
```

Each chat has its own folder and branch, so chats never share files. Details and exact next actions: [resume.md](resume.md).

## When it goes live

Same shape on a server: one app, one opencode, users install nothing. Two things must change first:

- **Model key.** The Go plan's caps are shared by everyone — fine for a demo, not for real users. Use a paid API key.
- **Safety.** opencode can run shell commands. On a shared server a prompt could make it read another user's folder or our `.env` (Google secret, Flagsmith admin key). Fine while only teammates are on the allowlist; before strangers, each workspace needs its own container that sees only its repo ([opencode.md](../opencode.md), parked in [on-hold.md](on-hold.md)).

## Teammates

- **Developers** run everything locally: install opencode, log in to its provider, copy the shared `.env`, `pnpm dev` ([setup.md](setup.md)). A `.env` line can't point at someone else's opencode: the app hands opencode a folder path that only exists on the machine running the app.
- **Everyone else** opens https://opencode.medhanshk.me — one laptop runs the app and exposes it through a Cloudflare tunnel (`pnpm tunnel`). Same projects, history and experiments for all.
