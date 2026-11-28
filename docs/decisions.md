# Decisions

**Stack: Next.js + FastAPI + opencode.** `apps/web` is UI only. `apps/api` (FastAPI) does sign-in, projects and the chat, and talks to opencode. `apps/opencode` starts `opencode serve`. The browser only talks to Next, which forwards `/auth/*` and `/api/*` to FastAPI, so cookies stay on one origin.

**Sign-in: Google + allowlist.** Ported from opencode_mobile's gateway: Google OAuth, signed state and session cookies, `ALLOWED_EMAILS`.

**Repos: GitHub OAuth App.** Users connect GitHub in one popup and pick a repo; we keep their token (encrypted, on our side) and the agent clones and pushes as them. Chosen over a GitHub App for its simpler setup, accepting that the `repo` scope reaches all of a user's repos. Replaces the earlier "one token in `.env`" shortcut.

**Agent: opencode does the work, we wrap it.** We never reimplement the agent loop, tools or memory. Pinned to opencode v2.3.0 (its HTTP API is marked experimental).

**Agent-driven, not hardcoded.** No stage machine, message classifying or canned prompts. opencode drives one natural conversation; we give it a few tools (`show_preview`, `publish`, later Flagsmith ones) through our own MCP server, registered per chat folder, plus a short set of instructions. The UI draws cards from those tool calls; Approve just sends a message. This is also what keeps it repo-agnostic.

**A folder and branch per chat.** Each chat is a git worktree on `le/<chat>`, so chats never share files. Publishing pushes that branch; the live link comes from the repo's own Vercel/Netlify GitHub integration.

**Screenshots before links.** Before/after screenshots (desktop + phone) from the project's dev server, taken with the installed Edge via Playwright. Faster than waiting for a deploy, and they work for any repo.

**Isolated agent config.** The app's opencode uses `apps/opencode/config/` instead of the host's personal config.

**Conversation lives in opencode, not in our DB.** Unlike recruit (which stores every message), we read history from the opencode session. Our SQLite stores only: projects, which session is each user's chat in a project, and a recruit-style `project_state` key/value per project. One source of truth.

**Flagsmith: CLI and Admin API for writes, MCP optional for reads.** Flagsmith's own agent guide says the MCP server can't start experiments. The agent uses `flagsmith` CLI / `flagsmith api`. Packaged later as one Agent Skill (also eligible for Track 04).

**Gate 2 by API.** `complete/` ends the experiment and sends the winner to 100% — no dashboard click needed.

**Target app: our own tiny `signup-demo`.** Its `AGENTS.md` holds the house rules (variants behind one flag, `@flagsmith/flagsmith`, `signup_completed`, commit to `exp/run-N`). Vercel builds every pushed branch.

**Flagsmith per repo.** Our org API key creates a Flagsmith project for each attached repo, so users don't have to connect Flagsmith themselves (connecting their own Flagsmith stays in [on-hold.md](on-hold.md)).

**Simulated traffic.** Allowed by the rules. `tools/simulate.py` uses the public client key; version B converts a bit more often. Use close rates (e.g. 10% vs 13%) so the confidence climbs believably.

**Model.** `OPENCODE_MODEL` in `.env`. DeepSeek Flash (Go plan) for everyday testing; the strongest model we have for the recorded demo. The Go plan has 5-hour and weekly caps shared by everyone.

**Storage: SQLite.** Until there is a VPS.

**Design: from recruit.** White ground, ink text, hairlines; Geist + Geist Mono labels + Newsreader serif headings; folding project rail; `rise` animation; reduced-motion respected.

**No time pressure.** Plans follow the ideal flow; deadlines never cut scope.

**Beginner audience.** Buttons for the gates (with `/flag`-style shortcuts for power users), a visible status rail, plain-number results.
