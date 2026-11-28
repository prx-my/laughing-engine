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
- **Different email = different chat, same files.** Each person has their own opencode session (history) per project, but all of them edit the same `.workspaces/<project>` folder. Two people asking for changes at once would collide.
- **State:** SQLite at `apps/api/data/app.db` (projects, user → session, `project_state`). Conversations are in opencode's own store.
- **Live progress:** one event stream per open chat, filtered to that user's session.

## Next: isolation per run

Each run gets its own branch `exp/run-N` in its own git worktree. Then two people (or two runs) never touch the same files. Part of the next build step ([plan.md](plan.md)).

## When it goes live

Same shape on a server: one app, one opencode, users install nothing. Two things must change first:

- **Model key.** The Go plan's caps are shared by everyone — fine for a demo, not for real users. Use a paid API key.
- **Safety.** opencode can run shell commands. On a shared server a prompt could make it read another user's folder or our `.env` (Google secret, Flagsmith admin key). Fine while only teammates are on the allowlist; before strangers, each workspace needs its own container that sees only its repo ([opencode.md](../opencode.md), parked in [on-hold.md](on-hold.md)).

## Teammates

- **Developers** run everything locally: install opencode, log in to its provider, copy the shared `.env`, `pnpm dev` ([setup.md](setup.md)). A `.env` line can't point at someone else's opencode: the app hands opencode a folder path that only exists on the machine running the app.
- **Everyone else** opens https://opencode.medhanshk.me — one laptop runs the app and exposes it through a Cloudflare tunnel (`pnpm tunnel`). Same projects, history and experiments for all.
