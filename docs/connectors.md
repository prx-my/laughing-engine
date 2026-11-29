# Connectors — plan

> Agreed 2026-11-29. This is the plan for the connector layer, not a description of
> what is built. Update the **Status** column as pieces land.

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

**Temporary setup (2026-11-29):** while the full app isn't on the VPS yet, a separate
Cloudflare tunnel `twigs` sends only `twig.vertexfold.com/api/webhooks/*` straight to a
local FastAPI. Retire it (tunnel + DNS record) when the app's own tunnel takes the hostname.

## Scope today

| Piece | Today | Status |
|---|---|---|
| WhatsApp (Meta Cloud API, verified number) | yes | webhook + sending built (`apps/api/channels/whatsapp.py`), live end to end on twig.vertexfold.com (2026-11-29); linking by code built |
| Shopify | yes | built: theme as the repo (connect, preview on a theme copy, publish); dev stores until Shopify approves |
| WordPress | yes | built: Twigs plugin (connect, private preview copy, publish with backup) |
| Telegram | backup channel if time allows | planned |
| Slack, Discord | roadmap | — |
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

- **GitHub repo + Vercel connected (Vercel OAuth in the profile):** Vercel builds the branch, we send its preview URL.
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
- opencode's built-in `question` tool is denied in `apps/opencode/config/opencode/opencode.json`: it waits
  for an answer in opencode's own UI, which neither WhatsApp nor the web can give, so the turn hung forever.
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

## Shopify — built (theme as the repo)

Script tags are gone: Shopify stopped accepting new ones on 1 Oct 2026 and stops running old ones on
1 Mar 2027. So a store's **theme** plays the part of a GitHub repo (`apps/api/shopify.py`):

| Step | GitHub project | Shopify store |
|---|---|---|
| Connect | GitHub OAuth | Shopify OAuth (`read_themes,write_themes`), expiring tokens refreshed automatically |
| Base | clone | git copy of the live (MAIN) theme, branch `live`, re-read at every new chat |
| Chat | worktree branch | worktree branch from `live`; the agent edits Liquid/CSS/JSON |
| Preview | dev server screenshots | changed files uploaded to a private copy of the theme (`themeDuplicate`, one per chat); screenshots of the store vs `?preview_theme_id=` |
| Publish | push a branch | changed files uploaded to the live theme (`themeFilesUpsert`, 50 per call) |
| A/B test | Flagsmith SDK in the code | Flagsmith's CDN build in `layout/theme.liquid`, same experiment tools |

- **One step for the merchant:** Connections → type the store name → **Connect** → approve on Shopify →
  you land in the store's project, ready to ask for changes.
- Store password only when needed: if the store shows visitors a password page (development stores
  always do), the agent asks for it, and Connections has a small "Store asks visitors for a password?" link.
- App: made in the Dev Dashboard (dev.shopify.com), not embedded, legacy install flow on,
  redirect `<each PUBLIC_URL>/auth/shopify/callback`, distribution **Public**. Keys go in
  `SHOPIFY_CLIENT_ID` / `SHOPIFY_CLIENT_SECRET`.
- **Gate for real merchants:** a public app that edits themes needs Shopify's theme-modification
  exemption and App Store review. Until then it installs on development stores only.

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
- **Is `twig.vertexfold.com` this repo's `apps/web` or a separate app?** Decides where the profile "Connect" UI lives.
- **Discord / Slack** — same adapter interface, later.
