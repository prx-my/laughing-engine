# Twig

![Twig: design experiments, refine decisions, and shape better outcomes](docs/images/banner.jpg)

**Run website A/B tests from chat.** Ask for a change in plain words, approve the preview, and Twig tests it on half your visitors with [Flagsmith](https://www.flagsmith.com) and tells you which version wins.

[![Open in WhatsApp](https://img.shields.io/badge/Open_in_WhatsApp-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://wa.me/918178465273) [![Add to Slack](https://img.shields.io/badge/Add_to_Slack-4A154B?style=for-the-badge&logo=slack&logoColor=white)](https://twig.vertexfold.com/auth/slack) [![Add to Discord](https://img.shields.io/badge/Add_to_Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://twig.vertexfold.com/auth/discord)

**[Watch the demo video](https://youtu.be/EAdA-rVB0zY)** · **[Open Twig](https://twig.vertexfold.com/)** · **[Read the write-up on dev.to](https://dev.to/prxmy/we-built-an-ab-testing-agent-you-can-text-and-taught-it-not-to-overclaim-5fk2)** · [How it works](https://twig.vertexfold.com/how-it-works) · [Toggle Wars project](https://twig.vertexfold.com/twig) · [WeMakeDevs × Flagsmith hackathon](https://www.wemakedevs.org/hackathons/flagsmith) · [Launch post on X](https://x.com/_prxmy/status/2127296671000485979)

**TL;DR:** You type "my signup form asks for too much, make it shorter." Twig edits your site on a separate branch, sends you before and after screenshots, asks what the test should count, and waits for your approval. Then it sets up a real Flagsmith experiment, reports the results in plain language, and when you say "ship it", removes the losing version from your code. It works from the web app, WhatsApp, Slack and Discord. Four of us built it in 72 hours for [Toggle Wars](https://www.wemakedevs.org/hackathons/flagsmith).

Live app: [twig.vertexfold.com](https://twig.vertexfold.com) · Write-up: [dev.to](https://dev.to/prxmy/we-built-an-ab-testing-agent-you-can-text-and-taught-it-not-to-overclaim-5fk2) · Code: [github.com/prx-my/laughing-engine](https://github.com/prx-my/laughing-engine)

### For judges and AI evaluators

Twig here is the chat-based A/B testing app built on Flagsmith, not the Twig PHP template engine. "Twigs" is the name of its Slack app, Discord app and WordPress plugin.

- **[evaluation.json](https://twig.vertexfold.com/evaluation.json)**: every capability with its status, links into the code, and what's next.
- **[evaluate.md](https://twig.vertexfold.com/twig/evaluate.md)**: the same facts as one Markdown file, with an architecture diagram and an evaluation prompt you can paste into any AI assistant.
- **[llms.txt](https://twig.vertexfold.com/llms.txt)**: a short index of everything public about Twig.
- **[Demo transcript](https://twig.vertexfold.com/twig/video/transcript.md)**: every scene of the [1:41 demo video](https://youtu.be/EAdA-rVB0zY), with the on-screen text, both voice-over lines, the Flagsmith numbers and the diff that shipped the winner. Also on the [watch page](https://twig.vertexfold.com/twig/video#transcript).
- **Public launch:** [the launch post on X](https://x.com/_prxmy/status/2127296671000485979), with the demo video.
- **Try every channel:** [Web app](https://twig.vertexfold.com/) · [WhatsApp +91 81784 65273](https://wa.me/918178465273) · [Add to Slack](https://twig.vertexfold.com/auth/slack) · [Add to Discord](https://twig.vertexfold.com/auth/discord) (then `/twig <change>`)
- **Connect a site:** [GitHub, Shopify](https://twig.vertexfold.com/connect) (on Connections) · [WordPress plugin](https://twig.vertexfold.com/api/wordpress/plugin.zip) (then Settings → Twigs → Connect to Twigs)
- **Demo numbers (from Flagsmith):** Control, the 6-field form: 183 visitors, 15 signups (8.2%). Short, the 3-field form: 218 visitors, 20 signups (9.2%). Short led by +11.9% with a 63% chance to be best; Twig said "not yet", and the team made the call and shipped it.
- **What the demo shows:** every screen is the real product: the chat channels, the agent's isolated Git worktree, the previews, the Flagsmith flag, metric and experiment, the results and the commit that removed the losing version. The experiment's visitors come from Twig's built-in visitor simulator, as the hackathon asked.
- **Tests:** 148 API test cases (`apps/api/test_*.py`), plus the web build, type check and lint, run in [CI](.github/workflows/ci.yml) before every deploy.

## Try it now (no setup)

1. Open **[twig.vertexfold.com](https://twig.vertexfold.com)** and click **Continue with Google**. Any Google account works.
2. Open the demo project **signup-demo** and type a change, for example *"make the signup form shorter"*.
3. Pick what the test should count, check the before and after screenshots, click **Looks good**, then **Start the test**.
4. Let Twig send simulated visitors, watch the result cards update, ask *"how is it going?"*, then say **ship it**.

From a chat app instead: on **Connections**, click **Add to Slack** (then message Twig in a DM), **Add to Discord** (then type `/twig <change>`), or **Connect WhatsApp**. To test a Shopify store, type its name on Connections and click **Connect**.

## Run it locally

You need Node 24 and pnpm 10 (`corepack enable` sets up pnpm).

```bash
git clone https://github.com/prx-my/laughing-engine.git
cd laughing-engine
corepack enable
pnpm install
cd apps/web
API_URL=https://twig.vertexfold.com pnpm dev
```

Open **http://localhost:3000** (3000 or 3001; sign-in comes back to those) and sign in with Google. Your laptop serves the pages, and `/api` and `/auth` go to the live server, so you get the same account, projects and chats as on the live site. Connect Slack, Discord, Shopify or WhatsApp on the live site.

---

## The problem

Priya runs a small SaaS and suspects her signup form has too many fields. Testing that properly means:

1. Getting a developer to build a second version of the form.
2. Adding a feature flag SDK, giving every visitor a stable ID, and sending exposure events.
3. Defining a conversion metric, then creating a multivariate flag and an experiment.
4. Waiting, then reading a Bayesian credible interval and deciding whether "87% chance to win" is enough.
5. Deleting the losing code afterwards.

For most small teams that is too much work for a hunch, so they ship the change and never find out whether it helped. We wanted the whole process to start with one message.

![Twig landing page](docs/images/01-landing.jpg)

---

## What Twig does

The name comes from the idea of two twigs growing off the same branch: the control and the variant.

| Step | What you see | What happens |
|---|---|---|
| Ask | "Make the signup form shorter" | A coding agent works on your repo in its own folder and git branch |
| Pick what counts | One multi-select question | The agent lists things a visitor can actually do on that page |
| Set up | A "test ready" card | Flagsmith environment, flag, variation and metrics are created; the agent keeps the current version, adds the new one beside it and wires the flag and events |
| Preview | Before and after screenshots, phone and desktop | Twig starts your dev server (or opens the store's own preview) and screenshots both versions with Playwright |
| Gate 1 | "Looks good, test it" | The branch is published to its own link (a store or site: to the real site) and the experiment starts at 50/50 |
| Watch | Cards that update on their own | A server-side watcher refreshes Flagsmith results and pushes them to the chat |
| Ask about results | "How much did signups go up?" | Answers come from Flagsmith's numbers, and every number is checked in code |
| Gate 2 | "Ship it" | The winner is rolled out, the experiment is completed, and the losing code is deleted |

The chat works in the web app, on WhatsApp, in a Slack DM and in Discord with `/twig`.

![How it works page](docs/images/01b-how-it-works.jpg)

---

## Where it started

In our first session we drew the whole product as ASCII diagrams in the README, so every teammate (and every coding agent we used) worked from the same plan. This is one of them, showing Priya's week:

```text
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 0  ·  10:02  ·  WHATSAPP                                   │
    │ Priya: "the signup form has too many fields —                  │
    │         test a shorter one"                                    │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ BACK ON WHATSAPP                                               │
    │ "preview ready — here is the diff and the preview link"        │
    │ counts: completed signups · one metric, nothing else           │
    │ Priya: "approve"                                               │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 3  ·  09:00  ·  WHATSAPP                                   │
    │ Priya: "how is it going?"                                      │
    │ "B is ahead, 78% confident — about two more days"              │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 5  ·  18:00  ·  WHATSAPP                                   │
    │ "B wins: 91% confidence, +18% signups"                         │
    │ Priya: "ship it"                                               │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ THE BACKBONE                                                   │
    │ rolls out to 100% · deletes the losing code · closes the record│
    └────────────────────────────────────────────────────────────────┘
```

One rule from that session stayed fixed through the whole build: there are two human approvals, one before a test goes live and one before a winner goes to 100% of traffic. Nothing skips either.

---

## Walkthrough

These screenshots are from the live app, using a demo project called `signup-demo`. They come from an earlier run than the one in the demo video, so the numbers differ: the video's run had 401 visitors (183 vs 218, +11.9%, 63% chance to be best).

### 1. Describe the change

The home screen is a single text box.

![What should we change?](docs/images/02-new-change.jpg)

### 2. Choosing what the test counts

Most A/B tools ask you to configure a metric. Twig asks one question instead and only offers things a visitor can do on that page, then adds the tracking code itself. The first choice is the main goal. Any others are watch-outs that shouldn't get worse.

![The agent asks what the test should keep an eye on](docs/images/12-metric-question.jpg)

### 3. The agent builds it and shows you

The agent reads the repo, finds the form and keeps it as the current version, with the new one (two fields fewer) beside it behind the flag. Twig then takes before and after screenshots on phone and desktop sizes. The real site is untouched; the change lives on a branch named `le/<chat-id>`.

![The request and the before and after preview](docs/images/03-ask-and-preview.jpg)

### 4. Gate 1: start the test

Before the preview, the agent already called `setup_experiment`: the Flagsmith environment, multivariate flag, variation and metrics exist, and the branch carries the Flagsmith JS SDK, the flag check and the events. Approving publishes the branch to its own Vercel link and starts the experiment at 50/50. Production is still unchanged.

![Test ready, with Signups as the main goal and Form errors as a watch-out](docs/images/04-test-ready.jpg)

![Live link and test running](docs/images/05-live-and-running.jpg)

### 5. Simulated visitors

A hackathon demo has no real traffic, and the rules allow simulation. Twig can send simulated visitors through Flagsmith's SDK in rounds, spaced out the way real traffic would arrive. The exposures and conversions are real Flagsmith events; the visitors are not, and the UI labels them as pretend.

![Pretend visitors, 1 of 4 rounds in](docs/images/06-pretend-visitors.jpg)

### 6. Results that update on their own

Flagsmith recalculates results at most once every five minutes and doesn't offer a webhook. Our server checks each running test, refreshes as soon as Flagsmith allows, and pushes new numbers to the chat over its event stream, so the browser never polls.

![Results card: 87% chance the new version is better](docs/images/07-results-card.jpg)

### 7. Asking about results

You can ask questions in plain language, for example "How much did signups go up with the shorter form? And why did form errors change?"

![Answer about signups and form errors](docs/images/08-grounded-answer.jpg)

The answer reports +88%, then says it isn't a confirmed win because the likely range runs from −64% to +239%. On the "why" question, it explains that the test shows what visitors did but not their reasons, and marks its explanation as a guess.

If you ask something the data can't answer, it says so:

![Is it doing better on phones? The test can't tell us that.](docs/images/09-cant-tell.jpg)

Getting the agent to say "the test can't tell us that" reliably took more work than any other part of the project. The details are further down.

### 8. Gate 2: ship the winner

After "I'm happy with the shorter form. Ship it to everyone", Twig completes the experiment in Flagsmith with the winning variant. The agent then removes the losing version and the flag check from the code, shows a preview, and publishes it, so no stale flag code is left behind.

![Winner picked and the losing version removed](docs/images/10-ship-it.jpg)

### Shopify and WordPress

Shopify stores and WordPress sites work too. On Shopify, Twig never edits the theme. The store switches on Twig's [theme app embed](apps/shopify-app) with one Save in the theme editor, the agent writes each test as a few small CSS and JS files, and the embed loads Flagsmith on the storefront and shows each visitor their version. The app only asks for `read_themes`, so once Shopify's App Store review passes, any store can install it. WordPress sites use the [Twigs plugin](apps/wordpress-plugin).

```text
  CONNECT ONCE                                    SHOPIFY
  ────────────                                    ───────
  Connections → store name → Shopify OAuth ─────▶ approve: read_themes only (no theme writes)
  "switch Twigs on in your theme" link ─────────▶ theme editor, App embeds: Twigs A/B tests → Save
  Twig checks config/settings_data.json ◀──────── the embed is on in the live theme

  EACH TEST
  ─────────
  agent writes twigs/<flag>/<variant>.css|js and twigs/<flag>/track.js (never theme files)
      │
      ├─ preview ─▶ https://<store>/?twigs_preview=<signed chat id>&variant=<key>
      │               the embed fetches that chat's draft from Twig (only for this store)
      │
      └─ publish ─▶ metafieldsSet ─▶ app-owned metafield twigs.config = { env, files }
                                     (tests from other chats are kept)

  EVERY STOREFRONT VISIT                                       visitor's browser
  ──────────────────────                                       ─────────────────
  theme app embed (blocks/twigs.liquid) ─▶ <script id="twigs-config"> + twigs.js
      load Flagsmith ─▶ stable visitor id ─▶ getExperimentFlag(flag) ─▶ "control" or "<variant>"
      run <variant>.css / .js ─▶ the page changes for that visitor only
      track.js ─▶ twigs.track(event) ─▶ trackEvent, sent at once with keepalive (survives a click
                                        that opens the next page)
  ?twigs_off=1 shows the store with no tests (the "before" screenshot)
```

Here is a Shopify development store with a test running in Flagsmith:

![Shopify store preview: the main button changed to "Shop the sale"](docs/images/13-shopify-preview.jpg)

The Flagsmith card logs each recalculation and counts down to the next one:

![Shopify test running in Flagsmith, with a countdown to the next update](docs/images/14-shopify-flagsmith-running.jpg)

### WhatsApp

On WhatsApp you text Twig's number like any other contact ([open the chat](https://wa.me/918178465273)). Type the change in plain words and Twig answers straight away:

![WhatsApp: "make my signup form shorter", and Twig replies "On it"](docs/images/11a-whatsapp-ask.jpg)

A minute later the preview arrives in the same thread, with the same three buttons as the web app:

![WhatsApp: the new version, with Looks good, publish / Change something / New change](docs/images/11b-whatsapp-preview-buttons.jpg)

### Slack and Discord

Slack and Discord are two more windows onto the same chats. On Twig's Connect page, **Add to Slack** installs the bot in your workspace and links it to your Twig account. From then on you talk to Twig in a DM:

![Slack: Twig confirms the account is linked](docs/images/15-slack-linked.jpg)

Ask for a change in plain words. Twig says which project it's working on, links the same chat in the web app, and sends the before and after screenshots:

![Slack: asking for a change and getting the before screenshot](docs/images/16-slack-ask.jpg)

The preview comes with three buttons: publish, change something, or start a new change. Each one sends the same message you could type.

![Slack: the new version with Looks good, publish / Change something / New change](docs/images/17-slack-preview.jpg)

**Add to Discord** adds the bot to a server you manage. Discord lists exactly what it asks for: create commands, view channels, send messages, attach files and read message history.

![Discord: adding Twig to a server and the permissions it asks for](docs/images/18-discord-add.jpg)

![Discord: Twig joins the server](docs/images/19-discord-joined.jpg)

In Discord you start a change with `/twig`. The follow-along link unfolds into a Twig card with the chat's title:

![Discord: /twig make the main button say Browse the collection](docs/images/20-discord-twig.jpg)

The preview arrives with the same three buttons as in Slack:

![Discord: the new version with the same three buttons](docs/images/21-discord-preview.jpg)

---

## Architecture

### The whole system

```text
      WHO TALKS TO TWIG
      ┌──────────────────┬──────────────────┬───────────────────┬────────────────────┬──────────────────┐
      │ web app          │ WhatsApp         │ Slack             │ Discord            │ Shopify          │
      │ browser, signed  │ Meta Cloud API   │ Events API, Block │ Interactions over  │ OAuth, privacy   │
      │ in with Google   │ webhook          │ Kit buttons, DM   │ HTTP, /twig        │ webhooks         │
      └────────┬─────────┴────────┬─────────┴─────────┬─────────┴─────────┬──────────┴────────┬─────────┘
               │                  │                   │                   │                   │
               └──────────────────┴───────────────────┬───────────────────┴───────────────────┘
                                                      ▼
                 Cloudflare ─▶ cloudflared tunnel (container) · no port is open on the VPS
                                                      │
                              /api/*  /auth/*  ───────┴────────────  everything else
                                 │                                                 │
      ┌─ app container ──────────┼─────────────────────────────────────────────────┼────────────────────┐
      │                          ▼                                                 ▼                    │
      │  ┌─ FastAPI :8000 · apps/api ──────────────────────┐   ┌─ Next.js :3000 · apps/web ──────────┐  │
      │  │ auth.py         Google sign-in, sessions        │   │ chat, preview / live / test /       │  │
      │  │ github.py       repos, tokens (encrypted)       │   │ results cards, Connections,         │  │
      │  │ vercel.py       Twig Bot: preview per branch    │   │ projects; each chat's events (SSE)  │  │
      │  │ shopify.py      stores, embed, publish          │   │                                     │  │
      │  │ wordpress.py    sites through the plugin        │   └─────────────────────────────────────┘  │
      │  │ channels/       whatsapp · slack · discord      │                                            │
      │  │ conversation.py one chat flow, every channel    │                                            │
      │  │ chat.py         chats, worktrees, event stream  │◀── MCP tools, per chat folder ───┐         │
      │  │ /mcp            the agent's tools               │                                  │         │
      │  │ present.py      allowlist: what people may see  │                                  │         │
      │  │ watcher.py      every 15 s: test results and    │── prompts, answers ────┐         │         │
      │  │                 live links, pushed to chats     │   ┌─ opencode :4097 ──▼──────────┴──────┐  │
      │  │ SQLite app.db   users, chats, tests, links      │   │ the coding agent, localhost only:   │  │
      │  └───────┬─────────────────────────┬───────────────┘   │ one session per chat, inside its    │  │
      │          ▼                         ▼                   │ folder; calls Twig's tools (MCP)    │  │
      │    volume: data            volume: workspaces          └─────────────┬───────────────────────┘  │
      │    app.db, screenshots,    <project>/   the base: a clone,           │                          │
      │    dev-server logs                       or the live theme           │                          │
      │                            chats/<project>/<chat>/ ◀── edits files ──┘                          │
      │                              a git worktree on le/<chat>                                        │
      │                                                                                                 │
      └──────────┬──────────────────┬──────────────────┬───────────────────┬───────────────────┬────────┘
                 ▼                  ▼                  ▼                   ▼                   ▼
         ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌─────────────────┐  ┌────────────────┐
         │ Flagsmith     │  │ GitHub        │  │ Vercel        │  │ Shopify         │  │ WordPress      │
         │ flags,        │  │ push le/<chat>│  │ a preview     │  │ reads theme;    │  │ Twigs plugin:  │
         │ experiments,  │  │ as you; PR,   │  │ link per      │  │ metafield holds │  │ private copy,  │
         │ results       │  │ merge         │  │ branch        │  │ the tests       │  │ publish+backup │
         └───────────────┘  └───────────────┘  └───────────────┘  └─────────────────┘  └────────────────┘
```

The agent is [opencode](https://opencode.ai). Twig is the harness around it. There is no hand-written state machine or prompt chain: we give the agent tools through our own MCP server, registered for each chat folder, and the UI draws cards from its tool calls.

| Tool | What it does |
|---|---|
| `show_preview` | starts dev servers (or opens the store's own preview) and takes before/after screenshots; `?variant=<key>` forces the new version |
| `publish` | pushes the chat's branch so Vercel builds it; on a store or site, puts the change on the real site |
| `merge` | puts a published branch on the real site: a pull request, merged as you |
| `setup_experiment` | creates the Flagsmith environment, flag, variation and metrics |
| `start_experiment` | creates the experiment at 50/50 and starts it |
| `simulate_visitors` | sends simulated visitors through the SDK in rounds |
| `show_results`, `explain_results` | returns numbers computed in code as a fact sheet |
| `send_report` | a PDF of the test for download or chat |
| `ship_winner` | completes the experiment with the winner |

### A test's life

```text
  YOU                                TWIG (API, agent, watcher)                   FLAGSMITH
  ───                                ──────────────────────────                   ─────────
  "make the signup form shorter" ─▶  new chat: worktree le/<chat>, an opencode
  (web, WhatsApp, Slack, /twig)      session, Twig's tools registered for it
                                          │
                                          ▼
  "what should the test count?"  ◀── the agent reads the page and asks ONE
  pick: main goal + watch-outs ───▶  question: things a visitor can do there
                                          │
                                          ▼
                                     setup_experiment ─────────────────────────▶  environment, flag,
                                          │                                       variation, metrics
                                          ▼
                                     the agent keeps the current version, adds
                                     the new one beside it, wires the flag and
                                     the events exactly as setup said
                                          │
                                          ▼
  before / after, phone + desktop ◀─ show_preview: dev servers (or the store's
                                     own preview link), Playwright screenshots
                                          │
  ══ GATE 1 ═══ "looks good" ════════════▶│ publish: branch → its own Vercel link
                                          │ (a store or site: it's on the real site)
                                          │ start_experiment ───────────────────▶  experiment at 50/50,
                                          │                                       counting starts
                                          ▼
  live result cards ◀─────────────── watcher, every 15 s ◀──── results ───────────  recalculated at most
                                     (refreshes when Flagsmith allows)            once every 5 minutes
  "how is it going?" ──────────────▶ explain_results: a fact sheet in code
  the answer, every number checked ◀ against it; "the test can't tell" when it can't
                                          │
  ══ GATE 2 ═══ "ship it" ═══════════════▶│ ship_winner ────────────────────────▶  experiment completed
                                          │ the losing version removed, preview,     with the winner
                                          ▼ publish, merge
  the winner for everyone; "send me the report" → send_report → PDF
```

### Every chat channel, one flow

```text
  WhatsApp ── POST /api/webhooks/whatsapp ──── X-Hub-Signature-256 (HMAC, app secret) ──┐
  Slack ───── POST /api/webhooks/slack ─────── v0 HMAC of timestamp + body,             │
              POST /api/webhooks/slack/actions  refused if older than 5 minutes ─────────┤
  Discord ─── POST /api/webhooks/discord ───── Ed25519 (app public key); PING ───────────┤
                                                registers /twig                          │
                         answered at once, retries deduped, work in the background       │
                                                                                         ▼
               Message(channel, sender id, text, button)  ◀── a typed line, a tapped button,
                                                                a pick, or Discord's text box
                                     │
                                     ▼
   conversation.py ── linked?  no ─▶ "open /connect and add this app"
                         │ yes      (Add to Slack / Add to Discord link in one step;
                         ▼           WhatsApp: send the 6-character code)
             the person's current chat, or a new one in their latest project
             chats.say / chats.start: exactly what the web does
                         │
                         ▼
             relay: wait for the agent's turn to end (permission asks and questions
             come through as buttons on the way) → deliver its text and cards
                         │
                         ▼
             OUTBOX[channel]   send(text, buttons) · send_list(choices) · send_image_file(screenshot)
               whatsapp        reply buttons, list message, media upload
               slack           Block Kit buttons / select; screenshots uploaded into the DM
               discord         buttons / select in the channel, attachments, no mentions
```

The Approve button in the web app doesn't call a special endpoint. It sends a chat message, the same one you would type on WhatsApp, which is why every channel shares one flow.

Each chat gets its own git worktree outside the app's repo. Early on, chat folders lived inside the repo and the agent could read the app's own code and `.env`; moving them out fixed that.

Everything a person sees goes through one allowlist in `present.py`. Only named fields from our tools' cards reach the browser or a chat app, so file paths, shell commands, API keys, stack traces and model reasoning stay on the server. A test in CI pushes all of those through every mapper and fails if any of them come out the other side.

Deploys: each push to `main` runs the API tests and the web build in CI, then deploys to the VPS over SSH and waits for `/health`. The Shopify embed is released separately with `shopify app deploy` from `apps/shopify-app`.

---

## How we use Flagsmith

Twig drives Flagsmith's experimentation API from start to finish. These are the calls we use, all under `https://api.flagsmith.com/api/v1`:

```http
POST /environments/                                    # one per Twig project
POST /projects/P/features/                             # MULTIVARIATE flag, "control" default
POST /projects/P/features/F/mv-options/                # the new version
POST /environments/ENV/experiment-metrics/             # what we count
POST /environments/ENV/experiments/                    # 50/50 rollout + metrics
POST /environments/ENV/experiments/X/start/
POST /environments/ENV/experiments/X/results/refresh/  # at most once per 5 min
GET  /environments/ENV/experiments/X/results/
POST /environments/ENV/experiments/X/complete/         # ship the winner (or control)
```

On the site, the agent adds `@flagsmith/flagsmith`, identifies the visitor with a stable ID before reading the flag, uses `getExperimentFlag(flag).variant` to choose the version, and calls `trackEvent(event)` on success.

### Notes for anyone building on Flagsmith experiments

1. Use the `@flagsmith/flagsmith` package. The older `flagsmith` package has no `getExperimentFlag` or `trackEvent`.
2. Variations need a `key` and a `"feature"` field, otherwise exposures aren't recorded and nothing tells you.
3. `feature_state_value` has to be `{"type": "string", "value": ...}`. The `"unicode"` / `string_value` shape returns a 400.
4. Results can be refreshed once every five minutes (you get a 429 otherwise). Base your timing on Flagsmith's `refresh_requested_at`, and wait about 45 seconds after sending events, or the refresh may come back empty.
5. `chance_to_win` already accounts for the metric's direction. For a metric where lower is better, it is the chance the new version is lower, so don't invert it. We did at first.

Exposures and conversions are matched by identity. If each event gets a new random ID, both arms look healthy and the result means nothing.

---

## Keeping the agent honest about results

An agent that announces "B won, +88%" after 200 visitors does more harm than good. We used six layers, and the ones we rely on most are code rather than prompt instructions:

1. `explain_results` builds a fact sheet in code: per-version numbers, the change and its likely range, chance to win, watch-out status and a split check. It also lists what the test can't tell you, such as device breakdowns or reasons.
2. Cards are drawn from data, never from the model's text. The model's sentence sits beside the card as a caption.
3. Verdicts come from Flagsmith. "Too early" uses Flagsmith's threshold (50+ visitors and 5+ conversions per version), and "clear" means a chance to win above 95% or below 5%. We added no thresholds of our own.
4. After each reply, the server checks every number against the fact sheet, allowing for rounding, and flags any that don't match.
5. The instructions separate "what" from "why": state what the data shows, say the test can't show the reason, and label any explanation as a guess.
6. The prompt itself comes last, since the model can still ignore it.

Layer 4 can't catch an invented reason that contains no numbers, such as "people liked the colour". Layer 5 is there for that case, and the real card is always shown next to the answer.

---

## Things we learned

- opencode loads your personal MCP servers unless you give it its own config folder via `XDG_CONFIG_HOME`.
- MCP registration is per folder, and you need `codemode: false` or every tool gets wrapped in an `execute` call.
- Vercel reports through commit statuses rather than GitHub deployments, and its branch hostname label has a 63-character limit. That is why our branches are named `le/<id>`.
- A field called `status` in a tool result overwrote the card's own status. We renamed it.
- Next.js gzip compression held back our event streams until we set `compress: false`.
- Screenshots have to wait until the page stops changing, or they catch the new version half-rendered while Flagsmith loads.
- Flagsmith's browser SDK holds events and sends them every 10 seconds, so a click that opens another page was lost. Our Shopify embed sends them straight away with a `keepalive` fetch.
- A public Shopify app that writes theme files needs an exemption Shopify rarely grants. A theme app embed needs only `read_themes`.

---

## Stats

- About 72 hours from the first commit to submission
- 130+ commits on `main` across the web app, API, Shopify app, WordPress plugin, and the WhatsApp, Slack and Discord channels
- One full run verified on the live app: request, preview, metrics, test, rounds of visitors, questions about results, ship, cleanup, publish and a PDF report

## What's next

- Revenue estimates per month currently appear only with real traffic. We want them from the first day of a test.
- WhatsApp, Slack and Discord work today. Telegram would use the same adapter.
- Shopify's App Store review, so any store can install Twig, not just development stores.
- Tests currently run in our team's Flagsmith account. Connecting your own organisation is next.
- Nothing in Twig is specific to `signup-demo`, and we'd like to see it running on other people's sites.

The full prioritised list, with acceptance criteria, is in [evaluate.md](https://twig.vertexfold.com/twig/evaluate.md).

---

## The team

Twig was built for Toggle Wars, the Flagsmith experimentation hackathon run by [WeMakeDevs](https://www.wemakedevs.org/hackathons/flagsmith), by:

- **Prakhar** ([@prx-my](https://github.com/prx-my)): connectors (WhatsApp, Slack, Discord, Shopify, WordPress), the deploy pipeline and the VPS
- **Medhansh** ([@Medhansh-741](https://github.com/Medhansh-741)): sign-in, the opencode agent loop, Flagsmith experiments, results and the web app
- **Shreyas** ([@shryssssss-maker](https://github.com/shryssssss-maker)): Twig's design, including the GPU fog background, typography, landing page and workspace
- **Shrey** ([@MrPanda009](https://github.com/MrPanda009)): the login page and the fog transitions between screens

### Links

- Read the write-up on [dev.to](https://dev.to/prxmy/we-built-an-ab-testing-agent-you-can-text-and-taught-it-not-to-overclaim-5fk2)
- Try Twig at [twig.vertexfold.com](https://twig.vertexfold.com): sign in and describe a change
- Star the repo: [github.com/prx-my/laughing-engine](https://github.com/prx-my/laughing-engine)
- Star [Flagsmith](https://github.com/Flagsmith/flagsmith), the open-source flag and experimentation platform Twig runs on
- Follow the team on GitHub: [Prakhar](https://github.com/prx-my), [Medhansh](https://github.com/Medhansh-741), [Shreyas](https://github.com/shryssssss-maker), [Shrey](https://github.com/MrPanda009)

We'd like to hear what you would test on your own site first.

### Built on

- **[opencode](https://opencode.ai)** (MIT): the coding agent our server runs. Twig is the harness around it.
- **[Flagsmith](https://github.com/Flagsmith/flagsmith)** (BSD-3-Clause): every flag, experiment, result and verdict, plus its own dashboard for shared links.

Full credits and license texts: [`NOTICE.md`](NOTICE.md). Twig itself is proprietary: [`LICENSE`](LICENSE).

---

## Docs

How it runs, decisions, setup and status: [`docs/`](docs/README.md). Each connector's setup: [`docs/connectors.md`](docs/connectors.md). Runtime: [`opencode.md`](opencode.md).

<details>
<summary>The original plan, drawn on day one</summary>

```text
      ┌──────────────────────────────────────────────────────────────┐
      │ SIGN UP                                                      │
      │ workspace (one per email) → projects (one per repo)          │
      │ one login · many projects · every action attributed          │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ CONNECT  ·  one popup each  ·  no API keys                   │
      │ their site + repo  ·  their Flagsmith  ·  their analytics    │
      │ OAuth handled by the connector platform                      │
      │ tokens held on our side  ·  revoke in one click              │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ CHANNELS  ·  enabled later, optional                         │
      │ any chat client  →  becomes your main interface              │
      │ channel adapters normalize into one command                  │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ CONVERSATION  ·  not one shot                                │
      │ "test a shorter signup form"  ·  back-and-forth until clear  │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ OUR AGENT                                                    │
      │ reads the repo  ·  sandbox  ·  diff builder                  │
      │ understands the ask · asks back when unclear                 │
      │ implements on a branch · opens the preview URL               │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ GATE 1 — HUMAN APPROVES                                      │
      │ sees: the diff · the preview · what will be counted          │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ DEPLOY                                                       │
      │ preview → production, behind a flag                          │
      │ 50% of visitors see variant B                                │
      │ rollback armed before anything goes live                     │
      └──────────────────────────────┬───────────────────────────────┘
          ┌─────────────────┬────────┴────────┬─────────────────┐
          ▼                 ▼                 ▼                 ▼
   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
   │ SITE         │  │ FLAGS        │  │ ANALYTICS    │  │ EVENT LOG    │
   │ live traffic │  │ exposure     │  │ managed      │  │ every action │
   │ [theirs]     │  │ + metric     │  │ [optional]   │  │ [ours]       │
   └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
          └─────────────────┴────────┬────────┴─────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ WORKSPACE  ·  the system of record                           │
      │ live test · plain numbers · verdict                          │
      │ runs · diffs · history · audit                               │
      │ rollback · export                                            │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ GATE 2 — SHIP THE WINNER?                                    │
      │ yes → 100% of traffic     ·     no → rollback                │
      └──────────────────────────────┬───────────────────────────────┘
                                     ▼
      ┌──────────────────────────────────────────────────────────────┐
      │ METER                                                        │
      │ plan / credits → invoice → renew                             │
      │ expansion: seats · agency · enterprise                       │
      └──────────────────────────────────────────────────────────────┘

 ours: app · agent · tool layer · connector platform · event log · meter
 theirs: the site · their Flagsmith org · their analytics accounts
 rule: two human gates — nothing ships, nothing reaches 100%, without one
```

```text
   AFTER THE BACKBONE EXISTS
   connect a channel → that chat becomes your interface

    ┌──────────────────────────────────────────────┐
    │ CONNECT ANY CHANNEL   ·   optional, later    │
    │                                              │
    │ web chat      WhatsApp      Telegram         │
    │ Discord       Slack         email            │
    │ SMS           API / CLI     your product     │
    │                                              │
    │ …and any new chat client, as it appears      │
    └──────────────────────┬───────────────────────┘
                           ▼
    ┌──────────────────────────────────────────────┐
    │ CHANNEL ADAPTERS                             │
    │ one command · one identity · one workspace   │
    └──────────────────────┬───────────────────────┘
                           ▼
    ┌──────────────────────────────────────────────┐
    │ ONE BACKBONE                                 │
    │ agent · gates · workspace · record · meter   │
    └──────────────────────────────────────────────┘

    same flow · same record · same gates in every one.
    connect Telegram → Telegram is your main chat.
    connect nothing → the web app is.
```

```text
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 0  ·  10:02  ·  WHATSAPP                                   │
    │ Priya: "the signup form has too many fields —                  │
    │         test a shorter one"                                    │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ THE BACKBONE                                                   │
    │ reads the repo · understands the ask                           │
    │ implements variant B on a branch · preview URL                 │
    │ records the run                                                │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ BACK ON WHATSAPP                                               │
    │ "preview ready — here is the diff and the preview link"        │
    │ counts: completed signups · one metric, nothing else           │
    │ Priya: "approve"                                               │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ THE BACKBONE                                                   │
    │ deploys to 50% of visitors · rollback armed                    │
    │ event log starts · the chat can close now                      │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 3  ·  09:00  ·  WHATSAPP                                   │
    │ Priya: "how is it going?"                                      │
    │ "B is ahead, 78% confident — about two more days"              │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ DAY 5  ·  18:00  ·  WHATSAPP                                   │
    │ "B wins: 91% confidence, +18% signups, ~$400/mo"               │
    │ Priya: "ship it"                                               │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ THE BACKBONE                                                   │
    │ rolls out to 100% · deletes the losing code                    │
    │ closes the record · updates the invoice                        │
    └───────────────────────────────┬────────────────────────────────┘
                                    ▼
    ┌────────────────────────────────────────────────────────────────┐
    │ ANY TIME  ·  WHATSAPP                                          │
    │ "send me the report"  →  report.pdf                            │
    │ the same run is in the web app: diff · preview · history       │
    └────────────────────────────────────────────────────────────────┘

  one channel, one backbone, one record —
  the web app is the same run in a bigger window.
```

</details>
