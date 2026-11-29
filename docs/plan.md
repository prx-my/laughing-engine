# Plan

**Twig** — ask for a change to your site in plain words, approve a preview, and let Flagsmith pick the version that wins.

**Hackathon:** Toggle Wars (WeMakeDevs × Flagsmith) — Track 02 (AI Agents and Feature Flags) and Track 01 (Test Something Real).
**Submission needs:** public GitHub repo · README with setup and how Flagsmith is used · short demo video.
We build toward the ideal flow in [`README.md`](../README.md) and [`opencode.md`](../opencode.md); deadlines don't cut scope.

**Live:** https://twig.vertexfold.com

## Shape of the app

```text
your workspace (one per email)
  ├─ connections: GitHub · Vercel · WhatsApp · Shopify stores · WordPress sites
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
  7  the agent asks what to measure: one multi-select (a main goal + watch-outs), only what this page can send
  8  the agent sets up the test in Flagsmith: the change behind a flag, those metrics, 50/50
  9  visitors (simulated in the demo, in rounds) → Flagsmith works out the chance to win → plain numbers,
     a results page with charts, and grounded answers to questions in the chat
 10  GATE 2  "ship it" → the winner goes to 100% · the losing version is removed
```

The agent works alone on reading the code, writing it, wiring the flag and reading results.
It stops for a person at **Gate 1** and **Gate 2**. That split is the Track 02 story.

## What's real

| Step | Status |
|---|---|
| Sign in | ✅ Google; `ALLOWED_EMAILS` (empty = any verified Google account) |
| Connect | ✅ GitHub (OAuth App), Shopify (theme as the repo), WordPress (Twigs plugin), WhatsApp (link by code) · ⚠️ Vercel built and unit-tested, **not live yet: the VPS `.env` needs the three `VERCEL_*` keys** |
| Chats | ✅ slug URLs from opencode's titles, nested under their project; web and WhatsApp see the same chats |
| Preview | ✅ `show_preview`: before/after, phone and desktop |
| Gate 1 → live link | ✅ `publish`: commit as you, push `le/<id>`; with Vercel connected the link comes from Vercel's API, otherwise from what the host reports to GitHub |
| What to measure | ✅ the agent asks one multi-select question (main goal first, then watch-outs); verified live |
| Test in Flagsmith | ✅ `setup_experiment` (several metrics: occurrence / count / sum / mean), `start_experiment` (goal: increase/decrease; watch-outs: not_decrease/not_increase), `simulate_visitors` (in rounds, one per Flagsmith recalculation) |
| Results | ✅ results card per metric; a snapshot at every recalculation; results page with charts and Export to PDF. ⚠️ rounds 2+ and the charts with real snapshots **not yet verified live** |
| Questions about results | ✅ `explain_results` fact sheet + a deterministic number check ([results-qa-guardrails.md](results-qa-guardrails.md)). ⚠️ unit-tested, **not yet tried live** |
| What the person sees | ✅ one allowlist boundary (`apps/api/present.py`): no paths, commands, keys, reasoning or raw errors reach the browser; leak test in CI |
| Gate 2 | ✅ `ship_winner`; the agent then removes the losing version and publishes. ⚠️ **not yet verified live** |
| Web UI | ⚠️ in Twig's design language; cosmetic polish handed to the UI side |

## Next, in order

1. **Finish the live end-to-end run** (chat `shorter-signup-form-fields-20bb76fb` on `signup-demo`): rounds 2–4 arrive, numbers and charts update, questions in the chat are answered from the fact sheet and pass the number check, then "ship it" → losing version removed → preview → publish.
2. **Connect Vercel live** once the VPS `.env` has `VERCEL_CLIENT_ID` / `VERCEL_CLIENT_SECRET` / `VERCEL_INTEGRATION_SLUG`, and the Integration console has the redirect `https://twig.vertexfold.com/auth/vercel/callback` and Projects (read/write) + Deployments (read).
3. **Submission:** README setup + Flagsmith usage, demo video.
4. UI polish (UI side).
