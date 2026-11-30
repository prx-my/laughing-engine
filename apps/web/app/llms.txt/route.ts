import {
  demoPath, flagsmithDocsUrl, hackathonName, hackathonUrl, projectDescription,
  projectPath, repositoryUrl, siteUrl, writeupUrl,
} from "@/lib/seo";

export function GET() {
  return new Response(
    `# Twig

> ${projectDescription}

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

## Project

- [Twig at Toggle Wars](${siteUrl}${projectPath}): Project overview, hackathon demo, and team.
- [Twig demo video](${siteUrl}${demoPath}): Video and timestamped walkthrough.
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
