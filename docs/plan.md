# Plan

**Twig** — ask for a change to your site in plain words, approve a preview, and let Flagsmith pick the version that wins.

**Hackathon:** Toggle Wars (WeMakeDevs × Flagsmith) — Track 02 (AI Agents and Feature Flags) and Track 01 (Test Something Real).
**Submission needs:** public GitHub repo · README with setup and how Flagsmith is used · short demo video.
We build toward the ideal flow in [`README.md`](../README.md) and [`opencode.md`](../opencode.md); deadlines don't cut scope.

**Live:** https://twig.vertexfold.com

## Shape of the app

```text
your workspace (one per email)
  ├─ connections: GitHub · Vercel (next) · WhatsApp · Shopify stores · WordPress sites
  └─ projects (one per repo, store or site)
       └─ chats (one per change you ask for)
```

## The flow

```text
  1  sign in (Google)
  2  connect a repo, store or site → it becomes a project
  3  ask for a change in plain words (web or WhatsApp) → a new chat
  4  the agent edits on the chat's own branch, shows before/after screenshots
  5  "change something" → it edits again → new screenshots
  6  GATE 1  "looks good, publish it" → live preview link
  7  the agent sets up the test in Flagsmith: the change behind a flag, a metric, 50/50
  8  visitors (simulated in the demo) → Flagsmith works out the chance to win → plain numbers
  9  GATE 2  "ship it" → the winner goes to 100% · the losing version is removed
```

The agent works alone on reading the code, writing it, wiring the flag and reading results.
It stops for a person at **Gate 1** and **Gate 2**. That split is the Track 02 story.

## What's real

| Step | Status |
|---|---|
| Sign in | ✅ Google; `ALLOWED_EMAILS` (empty = any verified Google account) |
| Connect | ✅ GitHub (OAuth App), Shopify (theme as the repo), WordPress (Twigs plugin), WhatsApp (link by code) · ❌ Vercel |
| Chats | ✅ slug URLs from opencode's titles, nested under their project; web and WhatsApp see the same chats |
| Preview | ✅ `show_preview`: before/after, phone and desktop |
| Gate 1 → live link | ✅ `publish`: commit as you, push `le/<id>`; live link for repos whose host reports to GitHub (Vercel today) |
| Test in Flagsmith | ✅ `setup_experiment`, `start_experiment`, `simulate_visitors` |
| Results | ✅ results card (chance to win, lift with range, rates, table), kept fresh by the server watcher and pushed to the chat |
| Gate 2 | ✅ `ship_winner`; the agent then removes the losing version and publishes. The clean-up after shipping is **not yet verified** end to end |
| Web UI | ⚠️ Twig's design language and layout are in place; many screens and details are still missing |

## Next, in order

1. **Verify Gate 2's clean-up** on the live app (ship → losing version removed → preview → publish).
2. **Connect Vercel** (Integration `twig-bot`): connect in Connections; adding a repo creates its Vercel project in your account; the live link is read from Vercel's API.
3. **Results dashboard** pinned in each project: greyed out until a test has data; the answer in one sentence, three numbers, conversion over time with its range, the traffic split, what's next, Export to PDF.
4. **Fill in the web UI** within the existing design language.
5. **Submission:** README setup + Flagsmith usage, demo video.
