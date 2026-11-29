# Results Q&A in the chat: grounded answers (agreed 2026-11-29)

People can ask about a test's results in the chat ("how much did signups go up?", "why did money spent drop?").
opencode answers, but only from the analytics we produce, never from its own guesses. Agreed with the user; to build.

## Order of work (the agreed to-do)

1. Metrics: agent asks a multi-select question before a test; several metrics per test *(done)*
2. Graph-first dashboard with fitting chart types *(in progress)*
3. **Grounded results Q&A in the chat** (this doc)
4. UI clean-up across every screen (use the `frontend-design` skill)
5. **Full run from the start in one flow.** Replaces resuming the old live run. New chat on `signup-demo`: change → preview → metrics multi-select → test → visitors in rounds → results + chat Q&A → dashboard → ship → clean-up.
6. Connect Vercel live (after the VPS keys)
7. Update docs (resume, flagsmith, connectors)

## The layers

Every layer works on Flagsmith's numbers and our tool outputs, never on repo content, so it is repo-agnostic.

| # | Layer | Where | Kind |
|---|---|---|---|
| 1 | **Fact sheet tool** `explain_results`: built in code from Flagsmith results. For every metric: per-version numbers, change and likely range, chance it's better, watch-out state, visitors so far, split check. Also says what the test *can't* tell (no breakdown by device or country, no reasons). | server | structural |
| 2 | **Cards are drawn from data**, never from the agent's words; its sentence is a caption next to the real card. | server + web | structural |
| 3 | **"What" vs "why" rule.** Say what the data shows; say the test can't show the reason; offer at most a guess, labelled as one and tied to the change made; suggest a follow-up test to check it. | agent instructions | prompt (supporting) |
| 4 | **Metric states copied from Flagsmith**: no thresholds of our own (see below). | server | structural |
| 5 | **Number check after each reply.** The server compares every number in the agent's reply with the fact sheet, allowing for rounding. A number not on the sheet is flagged: ask the agent to fix it, or show "check the numbers on the card". | server | structural, deterministic |
| 6 | **Instructions**: only quote numbers from `explain_results`, never estimate, say "the test can't tell us that" for anything outside it. | prompt | last layer |

Limit: layer 5 catches a made-up *number*, not a made-up *reason* written without numbers ("people liked the colour"). Layers 3 and 6 cover that, and they depend on the prompt, so they can't be fully locked down.

## "Too early to tell" without false positives

The user's concern: in a prototype, a strict check could mark everything "too early". It doesn't apply here:

- **The bar is Flagsmith's, not ours.** Flagsmith marks a metric as collecting until each version has 50+ visitors (and 5+ conversions for yes/no metrics). We copy its state rather than inventing a stricter one. In the live run, 400 simulated visitors gave "clear winner, 95%" after one round.
- **"Too early" ≠ "no clear difference".** "Too early" means Flagsmith hasn't got enough data, which is a fact. "No clear difference yet" means the likely range includes zero, and the numbers are still reported: "Signups are up 8%, but it could be anywhere from −3% to +19%." Nothing is blocked; the agent just can't claim certainty.
- **Looking early is fine; acting on noise isn't.** Optimizely and Spotify handle this in the statistics (always-valid inference), not by blocking answers. Flagsmith's chance-to-win and ranges already do that job; we don't stack a threshold of ours on top.

## Industry practice behind it

- **The model never computes numbers.** Grounded data-to-answer systems compute numbers in code first; the model only writes the sentence ([arXiv 2311.07592](https://arxiv.org/pdf/2311.07592v1.pdf), [arXiv 2410.20024](https://arxiv.org/pdf/2410.20024.pdf)). → layers 1–2
- **Every reply's numbers get checked.** The financial framework scores every response for numeric hallucination before showing it ([ar5iv 2311.07592](https://ar5iv.labs.arxiv.org/html/2311.07592)). Tracing each number back to the tool call that produced it is the proposed hardening ([arXiv 2410.21784](https://arxiv.org/pdf/2410.21784)). → layer 5
- **Prompt guardrails alone aren't enough.** Instruction-based guardrails shape behaviour but aren't hard limits ([Meilisearch](https://meilisearch.com/docs/capabilities/agentic_search/advanced/reduce_hallucination)); layered defences reduce invention without guaranteeing it ([DEV](https://dev.to/yaseen_tech/the-67-billion-numerical-hallucination-problem-454d), [Cresta](https://cresta.com/blog/grounding-reality---how-cresta-tackles-llm-hallucinations-in-enterprise-ai)). → layers 3 and 6 are extra layers only
- **Looking early is fine; acting on noise isn't.** Optimizely ([Stats Engine](https://www.optimizely.com/field-notes/articles/statistics-for-the-internet-age-the-story-behind-optimizelys-new-stats-engine), [always-valid inference](https://arxiv.org/pdf/1512.04922)) and Spotify ([peeking problem](https://confidence.spotify.com/glossary/peeking-problem)) handle it in the statistics. → layer 4
