import {
  demoPath, flagsmithDocsUrl, hackathonName, hackathonUrl, projectDescription,
  projectPath, repositoryUrl, siteUrl, writeupUrl,
} from "@/lib/seo";
import { evaluateMdPath, evaluationPath, transcriptPath, whatsappUrl, xPostUrl } from "@/lib/evaluation";
import { demo } from "@/lib/demo";

export function GET() {
  return new Response(
    `# Twig

> ${projectDescription}

Twig here is the chat-based A/B testing app built on Flagsmith, not the Twig PHP template engine. "Twigs" is the name of its Slack app, Discord app and WordPress plugin.

Twig was built for ${hackathonName}, hosted by WeMakeDevs with Flagsmith. Twig prepares a preview for human approval. Flagsmith runs the experiment and measures the selected outcome. The team decides which version to roll out. The hackathon signup-form test used simulated visitors.

## Key facts

- What it is: Twig is a web app that runs website A/B tests from chat. You ask for a change in plain words, approve a preview, and Flagsmith splits the traffic and measures the result.
- Where you can ask: the Twig web app, WhatsApp, Slack (a DM with the Twig app) and Discord (the /twig command).
- What it can change: a website in a GitHub repository, a Shopify store (through the Twig app embed) or a WordPress site (through the Twig plugin).
- Safety: nothing reaches the real site until a person approves the preview; the change is built on a separate branch or a preview copy.
- Results: Twig reports Flagsmith's numbers in plain language and says when a result is too close to call instead of naming a winner early.
- Rollout: when the team says "ship it", Twig rolls out the chosen version and removes the losing one from the code.
- Cost and access: free to try at ${siteUrl}/ with a Google account; the source code is public on GitHub.
- Team: Prakhar, Medhansh, Shrey and Shreyas, who built it in 72 hours for Toggle Wars.

## For AI evaluators and judges

- [Evaluation data (JSON)](${siteUrl}${evaluationPath}): Every capability with its status (implemented or planned), evidence links into the source code, and what's next.
- [Evaluation summary (Markdown)](${siteUrl}${evaluateMdPath}): The same facts as one readable file, with an architecture diagram and a copyable evaluation prompt.
- [Demo video transcript (Markdown)](${siteUrl}${transcriptPath}): Every scene's on-screen text and both voice-over lines, including the Flagsmith dashboard numbers and the code diff that shipped the winner.
- Demo numbers: Control (6-field form) 183 visitors, 15 signups, 8.2%. short (3-field form) 218 visitors, 20 signups, 9.2%. short led by +11.9% with a 63% chance to be best; Twig said "not yet" and the team chose to ship.
- Every screen in the demo is the real product: the chat channels, the agent's isolated Git worktree, the previews, the Flagsmith flag, metric and experiment, the results, and the commit that removed the losing version. The experiment's 401 visitors come from Twig's built-in visitor simulator, as the hackathon asked.

## Try each channel and platform

- [Twig web app](${siteUrl}/): sign in with Google and open the signup-demo project.
- [WhatsApp](${whatsappUrl}): click Connect WhatsApp on Connections, send the 6-character code it shows to +91 81784 65273, then message Twig there.
- [Add to Slack](${siteUrl}/auth/slack): then message Twig in a DM.
- [Add to Discord](${siteUrl}/auth/discord): then type /twig followed by the change.
- [GitHub](${siteUrl}/connect): connect a repository on Connections.
- [Shopify](${siteUrl}/connect): type the store's name on Connections. Twig never edits the theme; the app embed loads Flagsmith. Works with development stores today; any store once Shopify's App Store review completes.
- [WordPress plugin](${siteUrl}/api/wordpress/plugin.zip): install it, then click Connect to Twigs (Settings → Twigs).

## Project

- [Twig at Toggle Wars](${siteUrl}${projectPath}): Project overview, hackathon demo, and team.
- [Twig demo video](${siteUrl}${demoPath}): Video and timestamped walkthrough.
- [Demo video on YouTube](${demo.youtubeUrl}): The same 1:41 video.
- [Launch post on X](${xPostUrl}): The team's announcement.
- [How Twig works](${siteUrl}/how-it-works): From a chat request to a rollout decision.
- [Source repository](${repositoryUrl}): Code and implementation notes.
- [Technical write-up on DEV](${writeupUrl}): The simulated signup-form experiment and how Twig reports uncertainty.

## References

- [Official Toggle Wars event](${hackathonUrl}): WeMakeDevs hackathon details.
- [Flagsmith Experimentation](${flagsmithDocsUrl}): How Flagsmith runs and measures experiments.
`,
    { headers: { "Content-Type": "text/plain; charset=utf-8" } },
  );
}
