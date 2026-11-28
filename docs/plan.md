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
| 3 | Connect GitHub, pick a repo | ❌ one seeded repo (`signup-demo`), cloned with the host's git |
| 4–5 | Ask, converse | ✅ real |
| 6 | Implement | ⚠️ the agent can edit files, but only in the local clone; nothing pushed. It reads "test" as unit tests, not an A/B test |
| 7 | Preview link | ❌ |
| 8 | Gate 1 | ⚠️ "change it" works (it's chat); no Approve button |
| 9 | Flagsmith | ❌ from chat. ✅ proven by hand ([flagsmith.md](flagsmith.md)) |
| 10 | Results, Gate 2 | ❌ from chat. ✅ simulator and `complete/` proven by hand |

## Next, in order

1. **Connect GitHub (OAuth App).** "Connect GitHub" popup → user approves → picks a repo from their list → it becomes a project. Their token is stored on our side, encrypted; the agent clones and pushes as them, so every commit is theirs. Disconnect in one click.
2. **Branches and previews.** Each run gets its own branch `exp/run-N` in its own folder (git worktree), so people never share files. Push with the user's token, then post the preview link.
3. **Approve button + status rail.** Gate 1 as a button. A thin strip of dots on the right shows the stage at a glance; hovering or clicking opens the full list (understood → built → preview → approved → live → collecting → winner → shipped), each with one line of detail. Stored in `project_state`.
4. **Flagsmith from the chat.** Teach the agent that "test" means an A/B experiment behind a flag. A Flagsmith project is created per repo with our org key. The agent offers "Start the experiment?" after approval; `/flag` is the same as a shortcut.
5. **Results + Gate 2.** Simulated visitors from the app, numbers in plain words, "Ship it" calls `complete/`, then a PR that deletes the losing code.
6. **Previews for any repo.** "Connect Vercel" (or projects created in our Vercel team) so attached repos get previews, not just `signup-demo`.
7. **Submission.** README setup + Flagsmith usage, demo video.
