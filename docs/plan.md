# Plan

**Hackathon:** Toggle Wars (WeMakeDevs × Flagsmith) — Track 02 (AI Agents and Feature Flags) and Track 01 (Test Something Real).
**Submission needs:** public GitHub repo · README with setup and how Flagsmith is used · short demo video.
We build toward the ideal flow in [`README.md`](../README.md) and [`opencode.md`](../opencode.md); deadlines don't cut scope.

## The flow

```text
  1  sign in (Google)
  2  lands in chat
  3  "Connect GitHub" (one popup) → pick a repo
  4  "the signup form has too many fields — test a shorter one"
  5  back-and-forth until the ask is clear
  6  agent builds version B on exp/run-N — both versions behind one Flagsmith flag
  7  chat posts the Vercel preview link + diff + "what will be counted"
  8  GATE 1  approve → merge          ·  "make it smaller" → back to 6
  9  agent sets up Flagsmith: variations · metric · experiment 50/50 · start
 10  simulated visitors → Flagsmith computes chance to win → plain numbers in chat
     GATE 2  "ship it" → winner to 100% · agent opens a PR deleting the losing code
```

The agent works alone on: reading the repo, writing code, pushing, wiring the flag, creating the experiment, reading results.
It stops for a person at **Gate 1** (before anything gets traffic) and **Gate 2** (before anything reaches 100%). That split is the Track 02 story.

## What's real today

| # | Step | Status |
|---|---|---|
| 1 | Sign in | ✅ built (Google + allowlist). Real Google login not yet confirmed end to end |
| 2 | Chat | ✅ real: live tool steps, streamed replies, history per project |
| 3 | Connect GitHub, pick a repo | ✅ built: Connect GitHub (OAuth App), repo picker, project per repo, private repos cloned as the user. Not yet tried with a real GitHub account |
| 4–5 | Ask, converse | ✅ real |
| 6 | Implement | ⚠️ the agent can edit files, but only in the local clone; nothing pushed. It reads "test" as unit tests, not an A/B test |
| 7 | Preview link | ❌ |
| 8 | Gate 1 | ⚠️ "change it" works (it's chat); no Approve button |
| 9 | Flagsmith | ❌ from chat. ✅ proven by hand ([flagsmith.md](flagsmith.md)) |
| 10 | Results, Gate 2 | ❌ from chat. ✅ simulator and `complete/` proven by hand |

## Next, in order

**In progress: the preview flow** — see [resume.md](resume.md) for the exact state.

1. ~~Connect GitHub (OAuth App)~~ — built, see [architecture.md](architecture.md#github).
2. **Preview flow (in progress).** Many chats per project with slug URLs; each chat gets its own folder and branch; the agent calls our tools: `show_preview` (before/after screenshots) and `publish` (push the branch, return the live link). Approve is just a message. Agent-driven, repo-agnostic.
3. **Flagsmith.** Our instructions teach "test" = A/B experiment behind a flag; tools to create the experiment and show results; "ship it" ends it with the winner. Flagsmith project per repo.
4. **Status rail** fed by what the tools report.
5. **Previews for repos without a Vercel/Netlify GitHub integration** (screenshots already work for them).
6. **Submission.** README setup + Flagsmith usage, demo video.
