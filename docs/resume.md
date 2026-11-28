# Resume here

Paused on **2026-11-29** in the middle of building the preview flow. Read this first, then [plan.md](plan.md).

## What we're building right now

The whole flow up to a live link, driven by the agent, with the app only drawing what it does:

```text
user asks for a change (in plain words)
  → agent edits the code in the chat's own folder and branch
  → agent calls show_preview → chat shows before/after screenshots (desktop + phone)
  → user asks for a tweak → agent edits → show_preview again
  → user approves (button just sends "approved" as a message)
  → agent calls publish → branch pushed with the user's GitHub token → live link card
```

Flagsmith comes **after** this works.

Also part of this step:

- **Many chats per project**, each with a shareable slug URL from opencode's own title: `/p/<project>/<title-slug>-<id>`.
- **Sidebar like Claude Code's:** projects, each with its chats nested. New repo = new project; same repo = same project.
- Anyone signed in can **view** a chat by its link; only its owner can send.

## Rules we agreed (also in memory)

- **Agent-driven, not hardcoded.** No stage machine, no message classifying, no canned prompts or forced fresh chats. opencode decides; we give it tools and render their results.
- **Repo-agnostic.** Nothing tied to `signup-demo`; the agent works out each repo.
- **No time pressure, no production-safety detours** (it's a hackathon project).
- **Never add Claude as co-author** in any commit or PR.

## Proven by probes (all working)

| What | How |
|---|---|
| Our own tools for the agent | Register an MCP server **per chat folder**: `PUT /api/experimental/mcp/laughing-engine?location[directory]=<folder>` with `{"config":{"type":"remote","url":"http://127.0.0.1:8000/mcp","headers":{"x-le-key":…,"x-le-chat":<chat id>},"oauth":false,"codemode":false,"timeout":{"execution":300000}}}`. The `x-le-chat` header reaches our server, so each tool call knows its chat. Set `codemode:false`, or opencode wraps tools in an `execute` runner. Registrations are in memory — re-register before each prompt. |
| Our instructions | `PUT /api/experimental/session/<id>/instructions/entries/laughing-engine` with `{"value":"…"}`. Followed by the agent. |
| Chat titles | opencode names the session after the first reply (`Session.Info.title`, event `session.renamed`). |
| Clean agent | The app's opencode must not load the host's personal config (it pulled in treg, github, browse… MCPs). `apps/opencode/serve.mjs` now sets `XDG_CONFIG_HOME` to `apps/opencode/config/`. Logins/model keys are in the data folder, unaffected. |
| Screenshots | Playwright (Python) with the installed **Microsoft Edge** (`channel="msedge"`) — no browser download. Run as a separate process (`apps/api/shoot.py`) so it gets a normal event loop. |
| pnpm inside clones | Clones live inside this repo, which is a pnpm workspace; pnpm must get `--ignore-workspace` or it installs laughing-engine instead. |

## Groundwork files (committed in `28b2f4a`, not wired into the API yet)

| File | State |
|---|---|
| `apps/api/mcp_server.py` | Done: tiny MCP server (JSON-RPC over HTTP, `initialize` / `tools/list` / `tools/call`), checks `x-le-key`, passes `x-le-chat` to each tool. Probe-tested. Not wired into `main.py` yet. |
| `apps/api/shoot.py` | Done: `python shoot.py <url> <out.png> <width> <height>`. Tested. |
| `apps/api/workspace.py` | Written, **test unfinished**: `refresh_base` (fetch + detach at origin's default branch), `add_worktree`, `DevServers` (install deps with the right package manager, start `dev` on a free port, wait for it, keep it running), `screenshot`. The last test was stopped during `pnpm install` right after the `--ignore-workspace` fix. Re-run it first (below). |
| `apps/opencode/serve.mjs` + `apps/opencode/config/opencode/opencode.json` | Done: isolated opencode config. The opencode server was restarted with it. |
| `apps/api/pyproject.toml`, `uv.lock` | Added `playwright`. |

## Next actions, in order

1. **Re-run the workspace test**: refresh the `signup-demo` clone, add a worktree on `le/wstest`, start both dev servers, take one before and one after screenshot, then remove the worktree and branch. If a dev server dies, log its output to a file under `apps/api/data/` (not inside the repo folder, or `publish` would commit it).
2. **Chats in the DB**: table `chats(id, project, user_email, session_id, title, branch, directory, status, live_url, created_at, updated_at)`. Folder `.workspaces/chats/<project>/<id>`, branch `le/<id>` (renamed to `le/<title-slug>` before the first push).
3. **API routes**: `GET /api/projects` (with each project's chats for the user), `POST /api/projects/{p}/chats {text}` (refresh base → worktree → session at that folder → register MCP → set instructions → prompt), `GET /api/chats/{id}` (messages, permissions, busy, can_write; syncs the title), `POST /api/chats/{id}/messages|stop|permission/{rid}`, `GET /api/chats/{id}/events`, `GET /api/chats/{id}/shots/{file}`, `GET /api/chats/{id}/live`. Viewing open to any signed-in user; writing owner-only. Replaces the old one-chat-per-project routes in `chat.py`.
4. **Tools** in `mcp_server.py`, wired in `main.py` at `POST /mcp`:
   - `show_preview(path, summary?, dev_command?)` → dev server for base and chat folder → before/after × desktop/mobile into `apps/api/data/shots/<chat>/<n>-…png` → returns their URLs.
   - `publish(commit_message)` → `git add -A`, commit as the user (GitHub login + noreply email, **no co-author**), rename branch, push with `gh.git_env(owner)`, then poll GitHub deployments for the branch (`GET /repos/{full}/deployments?ref=<branch>` → statuses → `environment_url`) for up to ~2.5 min. Works for any repo with Vercel/Netlify's GitHub integration.
5. **Instructions text** (ours, generic): plain short sentences, no jargon; you're on a private branch; make the change, then call `show_preview` with the page that shows it and ask in one sentence if it looks right; on tweaks repeat; only on clear approval call `publish`, then share the live link; never commit/push/branch yourself.
6. **UI**: rail with projects and nested chats; routes `/p/[project]` (new chat) and `/p/[project]/[chat]`; render tool parts named `laughing-engine_show_preview` / `laughing-engine_publish` as a **preview card** (before/after, desktop/phone toggle, **Approve** + "Change something") and a **live card** (link, branch, GitHub link). Update the URL when the title arrives.
7. **`signup-demo`'s `AGENTS.md`**: drop the "wrap everything behind a Flagsmith flag" rules for now (they'd hide the change in screenshots); flag rules come back with the Flagsmith step, on our side.
8. **Run it as a naive user** on `signup-demo` through the whole flow, including a tweak, approval, the pushed branch and the Vercel preview link.
9. Update these docs, commit (no co-author), push.

## Running state when paused

- Servers were started from this Claude session (`api`, `web`, `opencode`, tunnel); they stop when it closes. To run yourself: `pnpm dev` and `pnpm tunnel`.
- The probe server on :8011 and the test dev servers are stopped; the test worktree was removed.
