# Connectors

How each connection works. Update the **Status** column as pieces land.

## Who owns what

| Area | Owner |
|---|---|
| Chat channels: WhatsApp, Telegram, Slack, Discord | Prakhar |
| Site connectors: Shopify, WordPress | Prakhar |
| Google sign-in, GitHub OAuth, OpenCode on the VPS (per-user workspaces) | Medhansh |
| Product web app at `twig.vertexfold.com` | Medhansh |

## Where it runs

Everything lives on one VPS behind a cloudflared tunnel.

```
internet ──▶ cloudflared ──▶ twig.vertexfold.com ──▶ Next :3000 ──/api/*──▶ apps/api :8000
                                                     (sign-in, profile)     /api/webhooks/* = Meta, Telegram, Slack
OpenCode  ──  private, never exposed; runs on the owner's OpenCode token, one workspace per user
```

Next already forwards `/api/*` to FastAPI and its sign-in gate skips `/api/`, so webhooks
need no extra routing. Each webhook checks its own signature instead of a session.


## Scope today

| Piece | Today | Status |
|---|---|---|
| WhatsApp (Meta Cloud API, verified number) | yes | webhook + sending built (`apps/api/channels/whatsapp.py`), live end to end on twig.vertexfold.com; linking by code built |
| Shopify | yes | built: theme as the repo (connect, preview on a theme copy, publish); dev stores until Shopify approves |
| WordPress | yes | built: Twigs plugin (connect, private preview copy, publish with backup) |
| Telegram | backup channel if time allows | planned |
| Slack | yes | built: Add to Slack links in one step, DMs and buttons, screenshots (`apps/api/channels/slack.py`) |
| Discord | yes | built: Add to Discord links in one step, `/twig`, buttons, a text box for changes, pictures (`apps/api/channels/discord.py`) |
| Plans / limits / billing | **not now** — no limits enforced | — |

## The flow, from chat

1. User sends a change request in chat.
2. OpenCode builds the variant (GitHub branch, or a snippet patch for Shopify/WordPress).
3. Preview goes back to the chat (see **Previews**).
4. **Gate 1** — `[Approve] [Reject]` buttons. Approve → Flagsmith flag + metric + experiment, test goes live.
5. Results on a schedule or when the user asks ("how is it going?").
6. **Gate 2** — `[Ship it] [Not yet]`. Ship → winner to 100%, made permanent, losing variant removed.
7. Any time: "send me the report" → PDF sent as a WhatsApp document.

## Previews

- **GitHub repo + Vercel connected (the Twig Bot integration, on the Connections page):** each repo gets its own Vercel project in your account (the one already linked to it, or a new one), Vercel builds the chat's branch, and the live link is read from Vercel's API.
- **No Vercel:** we send screenshots (before / after) in the chat, and the same screenshots appear on the web.
- **Shopify / WordPress:** the live site URL with `?twigs_preview=<variant>` — the snippet renders that
  variant for that visitor only and records no exposure. Plus screenshots.
- **Web:** every request is a thread (like a chat thread) holding the preview, diff, gates and results.
  *The web UI for threads is not being built now — this is the agreed shape for later.*

## Account linking (chat → user) — built

1. `/connect` → **Connect WhatsApp** → `POST /api/whatsapp/link` (normal session cookie, through Next's `/api/*` rewrite).
2. API returns a 6-character code (no 0/O/1/I), single use, valid 10 minutes, plus a `wa.me` link with the code prefilled.
3. User sends the code to the bot. The bot claims it and stores `(channel, handle) → user` in `chat_links`
   (one number per user per channel; linking a new number replaces the old one).
4. Unknown sender who sends anything else → "open <PUBLIC_URL>/connect and tap Connect WhatsApp".
5. `/connect` polls `GET /api/whatsapp` until linked; **Disconnect** calls `POST /api/whatsapp/disconnect`.

## WhatsApp ↔ the agent — built

A linked number is another window onto the same chats as the web (`apps/api/conversation.py`):

- A message continues the number's current chat, or starts one in the user's latest project
  (`chat.Chats.start`, the same code as the web) and replies with a link to follow it in the app.
- When the agent's turn ends, its text comes back. A `show_preview` card becomes Before/After phone
  screenshots (uploaded to WhatsApp, never a public link) plus **[Looks good, publish] [Change something]**.
  A `publish` card becomes the live link plus **[New change]**; a failed publish is plain text.
- "Looks good, publish" sends exactly what the web's approve button sends; the agent decides to publish.
- opencode permission requests become **[Allow] [Reject]** buttons.
- opencode's `question` tool (the agent asking with choices) becomes reply buttons, like on the web.
- Open: picking the project when a user has several (today: the project of their latest chat).

## WhatsApp specifics

- Webhook: `GET /api/webhooks/whatsapp` answers Meta's verify challenge (`WHATSAPP_VERIFY_TOKEN`).
  `POST` checks `X-Hub-Signature-256` with `WHATSAPP_APP_SECRET` and rejects anything unsigned.
- Meta retries deliveries — dedupe on message id.
- Status callbacks (sent / delivered / read) arrive on the same webhook — ignore them.
- Reply buttons: max 3, title ≤ 20 characters.
- **24-hour window:** free-form messages only within 24 h of the user's last message. After that only an
  approved template. Meta accepts the send, then reports the failure later as a `failed` status with error
  `131047`; the webhook answers that by sending the template `WHATSAPP_TEMPLATE_UPDATE` (no variables, one quick
  reply such as "Show me", language `en`). Tapping it reopens the window and the brain resends what was pending.
  **Submit the template in WhatsApp Manager early — review can take hours.**
- PDF reports: `document` message from a public URL. Scheduled reports (outside the window) need a template too.

## Slack and Discord — built

**Goal:** the same window onto chats as WhatsApp. Ask for a change, get Before/After pictures, tap
**Looks good, publish**, start the test, see results. Anyone can add Twigs to their own workspace
or server, like GitHub.

### One change first: channels plug into the conversation

`conversation.py` holds the whole chat flow but sends through `whatsapp.send` directly. Each
channel gets the same small outbox, and the conversation picks it by `msg.channel`:

| Outbox call | WhatsApp (today) | Slack | Discord |
|---|---|---|---|
| `send(to, text, buttons)` | reply buttons (max 3) | Block Kit buttons | message components (buttons) |
| `send_list(to, text, rows)` | list message | buttons (Slack has no list; ≤ 5 options) | select menu |
| `send_image(to, path, caption)` | media upload | `files.getUploadURLExternal` + complete | message attachment |

`relay()` takes the channel with the recipient. Nothing else in the flow changes: buttons still
send the same plain messages the web sends, and the agent decides.

### Slack

- **Install = link, one step.** Connections → **Add to Slack** → Slack's OAuth (v2) in the user's
  workspace. The reply carries the bot token for that workspace and the installing user's Slack id,
  so Twigs links `(slack, <team>:<user>)` to the signed-in user directly. No code to type. Bot
  tokens are stored encrypted per workspace, like GitHub's.
- **Talking:** a DM with the Twigs app (App Home, Messages tab). Events API at
  `POST /api/webhooks/slack` (`message.im`); button taps at `POST /api/webhooks/slack/actions`.
- **Safety:** every request checks Slack's signature (`v0` HMAC of timestamp and body with the signing
  secret, rejecting anything older than 5 minutes). Answer within 3 s and work in the background.
  Dedupe on `event_id`, because Slack retries.
- **Scopes:** `chat:write`, `im:history`, `files:write`. Public distribution on, no Marketplace
  listing (no review needed).
- **Needs from you:** a Slack app at api.slack.com from `apps/slack-app/manifest.yaml`, then
  `SLACK_CLIENT_ID`, `SLACK_CLIENT_SECRET` and `SLACK_SIGNING_SECRET` in the server `.env`.

### Discord

- **No always-on connection.** Reading plain DMs needs Discord's Gateway (a websocket kept open,
  and a new dependency). Use **interactions** over HTTP instead (`POST /api/webhooks/discord`):
  - `/twig <what to change>` starts or continues a chat in the channel where it's typed.
  - Buttons for publish, start and so on.
  - **Change something** opens a text box (a modal), so free-text replies work without the Gateway.
- **Install = link.** Connections → **Add to Discord** → OAuth with `bot applications.commands identify`.
  It adds the bot to their server and gives their Discord user id, so Twigs links `(discord, <user>)`.
  A `/twig` from someone not linked gets a private "connect at …/connect" reply.
- **Sending:** the bot posts in the channel where `/twig` was used, with its own token (no
  15-minute limit, unlike interaction replies). Pictures go as message attachments.
- **Safety:** every request checks Discord's Ed25519 signature with the app's public key. The
  `cryptography` package already does Ed25519, so no new dependency. Answer within 3 s (deferred),
  then follow up.
- **Set up (discord.com/developers → New Application "Twigs"):**
  1. **General Information:** copy the Application ID and Public Key.
  2. **Bot:** Reset Token, copy it. No privileged intents are needed (there's no Gateway).
  3. **OAuth2:** copy the Client Secret. Add the redirect `https://twig.vertexfold.com/auth/discord/callback`.
  4. **Installation:** Guild Install only. Install link: None, because Twigs makes its own link.
  5. Put `DISCORD_APP_ID`, `DISCORD_PUBLIC_KEY`, `DISCORD_BOT_TOKEN` and `DISCORD_CLIENT_SECRET` in the server `.env`.
  6. **General Information → Interactions Endpoint URL:** `https://twig.vertexfold.com/api/webhooks/discord`.
     Discord checks it on Save, and that PING also registers `/twig`.

### Web

Connections gets **Slack** and **Discord** rows like WhatsApp's: Add / Connected as … / Disconnect.
Connections is in the web app (Medhansh's), but the rows follow the WhatsApp row exactly.

### Build order

1. Outbox refactor, with WhatsApp unchanged and its tests green.
2. Slack: OAuth install and link, events, actions, outbox, tests with Slack faked, Connections row.
3. Discord: interactions, OAuth install and link, outbox, tests with Discord faked, Connections row.
4. On the live server: add the keys, then try each one end to end, like Shopify.

### Open

- Several projects per user: today a new chat goes to the latest project, same as WhatsApp.
- Discord without `/twig` (plain DMs) would need the Gateway. Later, if people want it.

## Shopify — built (tests through the app embed)

One step for the merchant: Connections → type the store name → **Connect** → approve on Shopify →
switch Twigs on in the theme editor (the link on Connections, then **Save**) → ask for changes.

- Store password only when needed: if the store shows visitors a password page (development stores
  always do), the agent asks for it, and Connections has a small "Store asks visitors for a password?" link.
- App config lives in `apps/shopify-app/shopify.app.toml` (not embedded, legacy install flow, scope
  `read_themes`, redirect `<PUBLIC_URL>/auth/shopify/callback`, compliance webhooks). Ship it and the
  embed with `shopify app config link` (once) then `shopify app deploy`. Keys go in
  `SHOPIFY_CLIENT_ID` / `SHOPIFY_CLIENT_SECRET`.
- Until App Store review passes it installs on development stores only.

### Why the app embed, and how it works

**Goal:** any merchant connects the way anyone connects GitHub: Connect → approve → ask for a change.
**Why the current design can't get there:** only reviewed apps install on real stores, and writing theme
files from a public app needs `write_themes` *plus* an exemption that Shopify keeps for rare cases. It
steers apps to theme app extensions, and forum reports show exemption requests like ours being denied.
So drop theme writes. Twigs ships **one app embed** and changes the page in the browser.

| Step | Today (dev stores) | Plan (any store) |
|---|---|---|
| Connect | OAuth `read_themes,write_themes` | OAuth `read_themes` only, then one click to switch the embed on |
| Base | git copy of the live theme | a chat repo of variant files; the live theme is copied **read-only**, so the agent knows the page's markup |
| Chat | agent edits Liquid/CSS/JSON | agent writes `twigs/<flag>/<variant>.css` / `.js` and `twigs/<flag>/track.js` (events, both versions) |
| Preview | private theme copy | `?twigs_preview=<signed chat id>&variant=<key>`: the embed fetches that chat's files from Twigs; "before" is `?twigs_off=1` |
| Publish | upload to the live theme | write the experiment to an app-owned metafield (`metafieldsSet` on the app installation); no theme file changes |
| A/B test | Flagsmith in `layout/theme.liquid` | Flagsmith loaded by the embed, which reads the metafield, picks the variant and sends `cta_click` |

**The embed (`apps/shopify-app/`, deployed with `shopify app deploy`):**
- One app embed block that reads `app.metafields.twigs.experiments`, loads Flagsmith's CDN build,
  identifies the visitor (same anonymous ID rules as GitHub repos), applies the variant's CSS/JS and
  wires the conversion event.
- Anti-flicker: hide only the target elements until the variant applies, capped at about 300 ms;
  fall back to control if Flagsmith is slow or down. Shopify checks storefront speed in review.
- Turning it on: after OAuth, send the merchant to
  `https://<shop>/admin/themes/current/editor?context=apps&activateAppId=<api_key>/twigs` and they
  click Save. Twigs confirms by reading the live theme's `config/settings_data.json`; until then
  Connections shows "Turn on Twigs in your theme". Forum reports say the link can open a draft theme
  after a theme switch, so use the live theme's ID instead of `current`.

**What this gives up:** variants run in the browser. Buttons, copy, banners, styling and hiding or
showing sections all work. Changes to what Liquid renders on the server (new sections, product logic)
don't. That fits CTA and copy tests, which are what Twigs runs.

**App Store work (needed whatever the design):**
- Compliance webhooks `customers/data_request`, `customers/redact`, `shop/redact`, declared in
  `shopify.app.toml`, verifying HMAC and answering 401 to bad signatures. `shop/redact` (48 h after
  uninstall) deletes the store's tokens, repos and chats.
- Listing, screenshots and a test store for the reviewer. One app can be in review at a time; review
  takes days to weeks.
- Check before building: whether review asks a non-embedded app (Twigs runs on its own site) to also
  open inside the Shopify admin. If it does, add a small embedded page that links to Twigs.

**Status:** built and tested with Shopify faked (`apps/api/test_shopify.py`). Left: deploy the app
(`shopify app deploy`), try it on a development store, then submit for review.

**To decide:** where variant files live long-term (the metafield size limit decides whether large
variants are served from Twigs instead), and whether the read-only theme copy is refreshed at every
chat, as the base is now.

## WordPress — built (theme as the repo, through the Twigs plugin)

WordPress has no OAuth and no API for theme files, so the **Twigs plugin**
(`apps/wordpress-plugin/twigs/twigs.php`, downloadable from Connections) adds a small one.
Same flow as Shopify (`apps/api/wordpress.py`, shared parts in `apps/api/sites.py`):

1. **Connect (one click in WordPress):** Settings → Twigs → **Connect to Twigs**. The browser goes to
   `/auth/wordpress` with a one-time token (signed out? sign in first, then back). Twigs hands the token
   to the site server-to-server and gets the site key in the reply, so the key never passes through a
   browser. You land in the site's project.
2. **Changes:** the base is a git copy of the active theme; each chat branches from it.
3. **Preview:** the plugin writes a private copy of the theme per chat (`<theme>-twigs-<chat>`), shown
   only with `?twigs_preview=<secret>` (then a cookie while browsing). Everyone else sees the live theme.
4. **Publish:** changed files go to the live theme; what they replace is backed up to
   `wp-content/twigs-backups/`.
5. **Safety:** every PHP file is parsed before it's written (a syntax error is refused, so no white
   screen); only theme text files (php, css, js, json, html…) can be touched; Twigs refuses to connect
   to private network addresses (`WORDPRESS_ALLOW_PRIVATE=1` lifts it for local development).

Verified against a real WordPress (Docker, Twenty Twenty-Five): connect, single-use token, broken PHP
refused, preview shows the change while the live page doesn't, publish with a backup.
Limits: block themes' templates edited in the Site Editor live in the database and override files.
Local development: `wp option update twigs_url http://localhost:3000` points the plugin at a local Twigs.

## What OpenCode's change must contain (GitHub repos)

The variant alone is not enough — without tracking the dashboard stays at zero. Every change OpenCode makes must:

1. Add the Flagsmith JS SDK (with events enabled) using the **client-side** environment key only.
2. Give each visitor a stable anonymous ID (stored in a cookie / localStorage) and **identify before reading the flag**.
3. Read the experiment flag (`cta_<slug>`) and render the variant by its key, falling back to **control** if
   Flagsmith is unreachable.
4. Send the conversion event (`cta_click`) with the **same** identity.
5. Never include the Flagsmith admin key in the repo.

Verify exact SDK calls and minimum SDK version against Flagsmith's
"set up with a coding agent" experimentation doc before writing the OpenCode prompt.

## Open questions

- **Which site a message is about.** One WhatsApp number, several sites per user — "change the button" is
  ambiguous. Proposal: the bot keeps an *active site* per user; asks once if unset; "switch to shop.com" changes it;
  every reply names the site. *To decide.*
