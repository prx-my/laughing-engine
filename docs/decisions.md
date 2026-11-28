# Decisions

**Workspace per email.** Each signed-in email has its own workspace: its projects (one repo = one project) and each project's chats. No organisations, teams or shared projects. Anyone signed in can *view* a chat by its link; only its owner writes in it.

**Connections belong to the workspace.** GitHub and Vercel are connected once per workspace, one popup each; tokens are stored encrypted on our side and can be disconnected in one click.

**Stack: Next.js + FastAPI + opencode.** `apps/web` is UI only. `apps/api` (FastAPI) does sign-in, projects, chats and our agent tools. `apps/opencode` starts `opencode serve`. The browser only talks to Next, which forwards `/auth/*` and `/api/*` to FastAPI, so cookies stay on one origin.

**Sign-in: Google + allowlist** (`ALLOWED_EMAILS`), signed session cookies.

**GitHub: OAuth App.** One popup; the agent clones and pushes as you, so every commit is yours. Chosen for its simple setup, accepting that the `repo` scope reaches all of your repos.

**Vercel: Integration popup.** Vercel has no plain OAuth login, so "Connect Vercel" is a Vercel Integration. With it we create each repo's Vercel project in your account and read preview addresses from Vercel's API.

**Flagsmith: the team's account, one Flagsmith project per app project.** Created for you with our organisation key, so beginners need no Flagsmith account. Writes go through the Flagsmith CLI and Admin API (the MCP server can't start experiments); `complete/` ends an experiment with the winner.

**Agent: opencode does the work; we wrap it.** Pinned to opencode v2.3.0 (its HTTP API is marked experimental). The app's opencode uses its own config folder, not the host's personal one.

**Agent-driven, not hardcoded.** No stage machine, message classifying or canned prompts. opencode drives one natural conversation; we give it tools (`show_preview`, `publish`, later Flagsmith ones) through our own MCP endpoint, registered per chat folder, plus short instructions. The UI draws cards from the tool calls; Approve just sends a message. This is also what keeps it repo-agnostic.

**A folder and branch per chat.** Each chat is a git worktree on `le/<chat id>`. Branch names stay short because hosts build preview addresses from them (Vercel's whole label must fit 63 characters).

**Screenshots before links.** Before/after screenshots (phone and desktop) from the project's dev server, taken with the installed Edge via Playwright. They're fast and work for any repo; the live link follows after approval.

**Conversation lives in opencode.** We read history back from the session; SQLite stores projects, chats (session, folder, branch, status, live link) and connections.

**Simulated traffic.** Allowed by the rules. `tools/simulate.py` uses the public client key; use close rates (e.g. 10% vs 13%) so the confidence climbs believably.

**Model.** `OPENCODE_MODEL` in `.env`; DeepSeek Flash (Go plan) for everyday use, the strongest model we have for the recorded demo.

**Storage: SQLite.** Hosting: one laptop shared through a Cloudflare tunnel.

**Design: from recruit.** White ground, ink text, hairlines; Geist, Geist Mono labels, Newsreader serif headings; folding project rail; `rise` animation; reduced motion respected. Plain words for a non-technical audience; technical steps fold away.

**No time pressure.** Plans follow the ideal flow; deadlines never cut scope.
