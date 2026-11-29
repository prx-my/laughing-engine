# Twig

Twig brings Flagsmith A/B testing to chat. Ask for a change to your website or store in plain words, approve the preview, and Twig tests it on half your visitors and tells you which version wins.

**[Open Twig](https://twig.vertexfold.com/)** · [How it works](https://twig.vertexfold.com/how-it-works) · [Toggle Wars project](https://twig.vertexfold.com/twig) · [WeMakeDevs × Flagsmith hackathon](https://www.wemakedevs.org/hackathons/flagsmith)

| Now | New version, after one chat message |
|---|---|
| ![The live store before: the main button says Shop products](docs/screenshots/store-before.jpg) | ![The same store with the test's new version: the button says Browse the collection](docs/screenshots/store-after.jpg) |

*A real Shopify development store. The theme was never edited; the change runs through the Twig app embed, and Flagsmith gives it to half the visitors.*

## What it does

1. **Ask** in the web app, WhatsApp, Slack or Discord: *"make the main button say Browse the collection"*.
2. **The agent builds it** in its own copy of your site and sends **before and after screenshots**.
3. **You approve**, it's published behind a Flagsmith flag, and you **start the test**: half your visitors get the new version.
4. **Flagsmith counts** views and clicks. Twig shows the numbers in plain words and says when there's a winner.
5. **Ship the winner**, or keep what you had.

Nothing reaches your real site until you approve it.

## Works with

| | How it connects | Status |
|---|---|---|
| **GitHub repo** | GitHub OAuth; the agent works on a branch; previews from Vercel (Twig Bot integration) or screenshots | live |
| **Shopify store** | **Add the store** → approve → switch Twig on in the theme editor (one Save). Scope is `read_themes` only: tests run through a [theme app embed](apps/shopify-app), never by editing theme files | live on development stores; any store once Shopify's App Store review passes |
| **WordPress site** | The [Twigs plugin](apps/wordpress-plugin) → *Connect to Twigs* | built |
| **Web chat** | [twig.vertexfold.com](https://twig.vertexfold.com/) | live |
| **WhatsApp** | Connections → *Connect WhatsApp* → send the code to the Twig number | live |
| **Slack** | Connections → **Add to Slack**: installs the app and links you in one step; talk to it in a DM | live |
| **Discord** | Connections → **Add to Discord**: adds the bot and links you; type `/twig <change>` in any channel | live |

![Connections: GitHub, WhatsApp, Slack, Discord, Shopify and WordPress](docs/screenshots/connections.jpg)

## One test, start to finish

Run live on the development store `twigs-demo-1tku2q8j`, from Discord.

**1. Switch Twig on in the store's theme.** After connecting, Connections links straight to Shopify's theme editor with Twig selected. One click on Save.

![Shopify theme editor: App embeds, Twigs A/B tests switched on](docs/screenshots/shopify-embed-on.jpg)

**2. Ask.** `/twig make the main button say Browse the collection`

![Discord: /twig quoted back, then "On it, working on twigs-demo"](docs/screenshots/discord-twig.jpg)

**3. Check the preview.** Before and after pictures, a private preview link to the real store, and buttons for what's next. The same chat is in the web app.

![Discord: the after screenshot and the Looks good, publish / Change something / New change buttons](docs/screenshots/discord-preview.jpg)

![Web chat: the preview card, Now says Shop products, New version says Browse the collection](docs/screenshots/chat-preview.jpg)

**4. Publish and start.** For a store, publishing already puts the test on the real site, and only the visitors the test picks see the new version.

![Web chat: the Published card, then Test running: half of your visitors now see the new version](docs/screenshots/chat-published.jpg)

**5. Flagsmith counts.** Checked with fresh browsers on the live store: an even split, each visitor's button matching their version, and clicks on the button counted in Flagsmith for that visitor's version, even when the click opens another page.

## How it's built

```text
internet ─▶ cloudflared ─▶ twig.vertexfold.com ─┬─ /api, /auth ─▶ FastAPI   apps/api  (connectors, chats, tools)
                                                └─ everything else ─▶ Next.js  apps/web  (the app)
OpenCode (apps/opencode): the agent, private, one workspace per user, calls Twig's tools over MCP
Flagsmith: one environment per project; flags, experiments and the numbers
```

| Path | What's there |
|---|---|
| [`apps/api`](apps/api) | FastAPI: sign-in, GitHub/Vercel, the Shopify and WordPress connectors, chat channels in [`channels/`](apps/api/channels) (WhatsApp, Slack, Discord) through one [`conversation.py`](apps/api/conversation.py), the agent's tools, Flagsmith |
| [`apps/web`](apps/web) | Next.js app: projects, chats, previews, results, Connections |
| [`apps/shopify-app`](apps/shopify-app) | Shopify app config and the theme app embed ([`twigs.js`](apps/shopify-app/extensions/twigs-embed/assets/twigs.js)), plus [`embed-check.js`](apps/shopify-app/embed-check.js) |
| [`apps/slack-app`](apps/slack-app) | The Slack app manifest |
| [`apps/wordpress-plugin`](apps/wordpress-plugin) | The Twigs WordPress plugin |
| [`deploy`](deploy) | One container (OpenCode + API + web) and cloudflared; every push to `main` is tested and deployed |

Every chat channel is the same window onto the same chats as the web: a channel turns what people type or tap into one message, and `conversation.py` sends replies back through that channel's outbox (text, buttons, pictures). Webhooks check each platform's own signature: Meta HMAC, Slack `v0`, Discord Ed25519, Shopify HMAC.

## Run it

- **Use it:** [twig.vertexfold.com](https://twig.vertexfold.com/), sign in with Google.
- **Work on it:** [`docs/setup.md`](docs/setup.md) (the web app against the live API, or everything locally). Keys are listed in [`.env.example`](.env.example).
- **Connectors:** [`docs/connectors.md`](docs/connectors.md) has the setup for each one: the Shopify app and embed (`shopify app deploy` from `apps/shopify-app`), the Slack app from its manifest, the Discord application, WhatsApp.

## Recent work

| PR | What |
|---|---|
| [#9](https://github.com/prx-my/laughing-engine/pull/9) | Shopify for any store: theme app embed, `read_themes` only, compliance webhooks |
| [#10](https://github.com/prx-my/laughing-engine/pull/10) | Clicks and views reach Flagsmith even when a click opens another page |
| [#11](https://github.com/prx-my/laughing-engine/pull/11) | Stores and sites say "it's on your real site" after publishing |
| [#12](https://github.com/prx-my/laughing-engine/pull/12) | Slack: Add to Slack, DMs, buttons, screenshots |
| [#13](https://github.com/prx-my/laughing-engine/pull/13) | Store previews show the right version from any chat |
| [#14](https://github.com/prx-my/laughing-engine/pull/14) | Discord: Add to Discord, `/twig`, buttons, a text box for changes |
| [#15](https://github.com/prx-my/laughing-engine/pull/15) | A second test on the same site waits for your say-so (open) |

## Docs

What we're building now, decisions, setup and status: [`docs/`](docs/README.md). Runtime notes: [`opencode.md`](opencode.md).

## The vision

The long-term product flow, kept as it was drawn.

<details>
<summary>Product flow, channels, and a test told as a story</summary>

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
