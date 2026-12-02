# Decisions

**Workspace per email.** Each signed-in email has its own workspace: its connections, its projects (one repo, store or site = one project) and each project's chats. No organisations, teams or shared projects. Anyone signed in can *view* a chat by its link; only its owner writes in it.

**Seeded repos are open to everyone, as themselves.** When someone connects GitHub (and again before they publish or merge), Twig invites them to each seeded repo as a collaborator using the repo owner's connection, then accepts the invite with their own token. From then on their token pushes, opens the pull request and merges it, so GitHub shows them as the author. The live card's "Put it on my real site" button sends a message; the agent calls `merge` (a squash merge into the default branch). Previews for a seeded repo in someone else's GitHub come from the owner's Vercel project, through what GitHub reports.

**No emojis in replies**: the instructions say so, and `present.no_emoji` strips them from every reply (and each streamed piece) before it reaches the web or WhatsApp. Tool inputs and files are untouched.

**Connections belong to the workspace**, one popup (or one code) each; tokens are stored encrypted with `TOKEN_ENCRYPTION_KEY` and can be disconnected in one click.
- **GitHub: OAuth App.** The agent clones and pushes as you, so every commit is yours. Chosen for its simple setup, accepting that `repo` scope reaches all your repos.
- **Vercel: Integration (`twig-bot`).** Vercel has no plain OAuth login. With it we create each repo's Vercel project in your account and read preview addresses from Vercel's API. Built (`apps/api/vercel.py`): reuse the Vercel project already linked to the repo, else create one; previews are made public (Deployment Protection off for previews) so links, screenshots and simulated visitors get through. Repos added before connecting are linked on connect; a seeded repo in your own GitHub is linked too.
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

**Visit stats: self-hosted Umami, first-party.** Like Vercel Analytics (pages, referrers, countries, devices, clicks, page speed) without moving off the VPS: Umami runs next to the app and the site sends to its own `/_t/*`, so ad blockers and Cloudflare's visitor headers work. Every click is counted by name; names that come from people's data (projects, chats, repos) get a fixed `data-track` name, and emails and phone numbers are replaced. No cookies. See [stats.md](stats.md). **2026-12-02:** moved to the shared Umami at stats.prxmy.in that counts every site on the VPS, so it no longer runs in this repo; Twig's tracker, click names and `/_t/*` addresses are unchanged.

**Design: Twig.** The design language and overall layout are set (ivory fog background, Cormorant Garamond titles, the project rail, chat and cards); new screens follow it. Plain words for a non-technical audience; technical steps fold away.

**No time pressure.** Plans follow the ideal flow; deadlines never cut scope.

**One boundary for what a person sees (`apps/api/present.py`).** Allowlist, not blocklist: only named fields of our tools' cards reach the browser and WhatsApp. opencode's tool names and inputs (paths, commands), its reasoning, raw errors, flag and environment keys stay on the server; steps show what *kind* of work was done. Errors are shown as written only when written for people (`PersonError` or `"plain": True`); anything else is a fixed sentence with a log reference. A leak test in CI pushes paths, commands, keys and tracebacks through every mapper. Follows OWASP (allowlisted responses; generic errors, details in the log).

**The person picks what a test counts.** Before a test the agent asks one multi-select question, offering only what a visitor can do on that page (it adds the tracking itself), counted the four ways Flagsmith can: did it, how many times, total, average. First pick = main goal; the rest are watch-outs that mustn't get worse.

**Verdicts are Flagsmith's, never ours.** "Too early" = Flagsmith's bar (50+ visitors per version, 5+ conversions for yes/no metrics). Clear = Flagsmith's chance to win above 95% (or below 5%); between = "no clear difference yet", with the numbers still reported. No thresholds of our own.

**Answers about results are grounded** ([results-qa-guardrails.md](results-qa-guardrails.md)): numbers are computed in code (`explain_results`), the agent only writes sentences, and every number in its reply is checked against the results.

**Preview links show the named version at once.** The test wiring tells the agent to show the new version straight away when the URL says `?variant=…`, without waiting for Flagsmith: previews are taken where Flagsmith may be slow. Screenshots also wait until the page stops changing.
