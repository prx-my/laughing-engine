# Decisions

**Workspace per email.** Each signed-in email has its own workspace: its connections, its projects (one repo, store or site = one project) and each project's chats. No organisations, teams or shared projects. Anyone signed in can *view* a chat by its link; only its owner writes in it.

**Connections belong to the workspace**, one popup (or one code) each; tokens are stored encrypted with `TOKEN_ENCRYPTION_KEY` and can be disconnected in one click.
- **GitHub: OAuth App.** The agent clones and pushes as you, so every commit is yours. Chosen for its simple setup, accepting that `repo` scope reaches all your repos.
- **Vercel: Integration (`twig-bot`).** Vercel has no plain OAuth login. With it we create each repo's Vercel project in your account and read preview addresses from Vercel's API. *Not built yet.*
- **Shopify and WordPress: the theme is the repo** — a git copy of the live theme, a branch per chat, previews on a private theme copy, publish writes the live theme. See [connectors.md](connectors.md).
- **WhatsApp: another window onto the same chats**, linked to your account with a short code.

**Flagsmith: the team's account, one environment per project.** The free plan allows one Flagsmith project, so each app project gets its own environment inside it; flags carry the project's name because they're shared across environments. Beginners need no Flagsmith account. Writes go through the Admin API with the team key (the MCP server can't start experiments). Details: [flagsmith.md](flagsmith.md).

**Agent: opencode does the work; we wrap it.** Pinned to opencode v2.3.0 (its HTTP API is marked experimental). The app's opencode uses its own config folder, not the host's personal one.

**Agent-driven, not hardcoded.** No stage machine, message classifying or canned prompts. opencode drives one natural conversation; we give it tools through our own MCP endpoint, registered per chat folder, plus short instructions (`apps/api/tools.py`). The UI — web or WhatsApp — draws cards from the tool calls; Approve just sends a message. This also keeps it repo-agnostic.
- Change tools: `show_preview` (before/after screenshots; `?variant=<key>` forces the new version of a test) and `publish`.
- Test tools: `setup_experiment`, `start_experiment`, `simulate_visitors`, `show_results`, `ship_winner`.
- When the agent asks with choices (opencode's question tool), the web shows one button per option (plus a text box when a custom answer is allowed) and WhatsApp shows reply buttons.

**A folder and branch per chat, outside the repo.** Each chat is a git worktree on `le/<chat id>` under `WORKSPACES_DIR` (`/workspaces` on the VPS, `%LOCALAPPDATA%\laughing-engine\workspaces` on Windows), so the agent can't wander into the app's own code or `.env`. Branch names stay short because hosts build preview addresses from them (Vercel's label must fit 63 characters).

**Screenshots before links.** Before/after screenshots (phone and desktop) from the project's dev server, taken with Playwright (installed Edge/Chrome on a laptop, Playwright's Chromium on the VPS). Fast, and they work for any repo; the live link follows after approval.

**The server watches; the browser is told.** Flagsmith can't push results and allows one recalculation per 5 minutes, so a server watcher recalculates at the first allowed moment and pushes changes (results, live links) down the chat's event stream. No polling in the browser.

**Conversation lives in opencode.** We read history back from the session; SQLite stores projects, chats, tests and connections.

**Simulated traffic.** Allowed by the rules. `simulate_visitors` sends identities through Flagsmith's SDK with the public client key at rates the agent picks (default 10% vs 13%).

**Model.** `OPENCODE_MODEL` (DeepSeek Flash on the Go plan for everyday use; the strongest model we have for the recorded demo).

**Hosting: one VPS, one container.** `twig.vertexfold.com` runs opencode, the API and the web app in one Docker container behind cloudflared, with no open ports. Every push to `main` is tested by CI and then deployed to the VPS — pushing to `main` is the agreed way to ship.

**Design: Twig.** The design language and overall layout are set (ivory fog background, Cormorant Garamond titles, the project rail, chat and cards); new screens follow it. Plain words for a non-technical audience; technical steps fold away.

**No time pressure.** Plans follow the ideal flow; deadlines never cut scope.
