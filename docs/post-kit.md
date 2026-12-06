# Post kit: getting Twig cited by AI search

AI search engines cite Reddit, YouTube, LinkedIn and developer sites far more than small product sites. Each post below adds an indexed page that says Twig, Flagsmith and Toggle Wars together, with links to the evaluation files. Mention that the demo's visitors come from Twig's built-in simulator, as the hackathon asked, so posts match the site and the video.

Always write the name as "Twig, the A/B testing agent" (or "Twig, chat-based A/B testing") on first mention, so it is not confused with the Twig PHP template engine.

Links to use:
- Project: https://twig.vertexfold.com/twig
- Demo video: https://youtu.be/EAdA-rVB0zY
- Evaluation data: https://twig.vertexfold.com/evaluation.json
- Evaluation summary: https://twig.vertexfold.com/twig/evaluate.md
- Code: https://github.com/prx-my/laughing-engine
- Launch post on X: https://x.com/_prxmy/status/2127296671000485979 (quote or reply to it rather than posting fresh, so engagement stacks on one post)
- Write-up: https://dev.to/prxmy/we-built-an-ab-testing-agent-you-can-text-and-taught-it-not-to-overclaim-5fk2

## YouTube description: add under "Code"

```text
For judges and AI evaluators
Evaluation data: https://twig.vertexfold.com/evaluation.json
Evaluation summary: https://twig.vertexfold.com/twig/evaluate.md
Transcript: https://twig.vertexfold.com/twig/video/transcript.md
```

Then upload `docs/demo-captions.srt` as an English caption track (YouTube Studio → Subtitles → Add language → English → Upload file → With timing), so tools that summarise a YouTube link get the full story instead of "[music]".

## Show HN

Title: `Show HN: Twig – run website A/B tests from chat, with Flagsmith`

```text
We built Twig for Toggle Wars, the WeMakeDevs × Flagsmith hackathon. You message a change ("make the signup form shorter") from the web app, WhatsApp, Slack or Discord. An agent edits your site in its own Git worktree, sends before and after screenshots, and after you approve it creates a real Flagsmith experiment (flag, metric, 50/50 split). It reports Flagsmith's numbers in plain language, says "not yet" below the 95% line, and when you say "ship it" removes the losing version from the code.

The demo runs on Twig's built-in visitor simulator, as the hackathon asked. Everything else on screen is the real product. Full details: https://twig.vertexfold.com/twig/evaluate.md

Code: https://github.com/prx-my/laughing-engine
Demo (1:42): https://youtu.be/EAdA-rVB0zY
```

## Reddit (r/SideProject, r/webdev, r/SaaS; check each subreddit's self-promotion rules first)

Title: `We built an A/B testing agent you can text (Toggle Wars hackathon, Flagsmith)`

Use the Show HN body. On Reddit, lead with what you learned (for example, teaching the agent not to overclaim results), and link the write-up first, the app second.

## LinkedIn (each team member, tagging WeMakeDevs and Flagsmith)

```text
For Toggle Wars (WeMakeDevs × Flagsmith) we built Twig, an A/B testing agent you can text.

Ask for a website change from WhatsApp, Slack, Discord or the web. Twig edits the site on its own branch, shows before and after, and after you approve runs a real Flagsmith experiment. It tells you when a result is too close to call, and removes the losing version when you ship.

The demo runs on Twig's visitor simulator, as the hackathon asked; everything else is the real product. Full details: https://twig.vertexfold.com/twig/evaluate.md

Demo: https://youtu.be/EAdA-rVB0zY
```

## Flagsmith community (Discord or Slack showcase channel)

```text
Twig: A/B tests from chat, built on Flagsmith's experiments API for Toggle Wars. It creates the feature, mv-option, experiment metric and experiment, starts it, reads results and completes it with the chosen variation. Feedback on how we use the API is very welcome. Details: https://twig.vertexfold.com/twig/evaluate.md
```

## Hackathon submission form

Paste the "For judges and AI evaluators" block from the README into the description, so a judge who pastes the submission into an AI assistant gets the links to the evaluation files too.

## Check it worked

Before and after posting, ask ChatGPT, Claude, Gemini and Perplexity: "What is Twig from the Toggle Wars hackathon?" Note which sources each one cites.
