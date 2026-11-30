import {
  demoPath, flagsmithDocsUrl, hackathonName, hackathonUrl, projectDescription,
  projectPath, repositoryUrl, siteUrl, writeupUrl,
} from "@/lib/seo";

export function GET() {
  return new Response(
    `# Twig

> ${projectDescription}

Twig was built for ${hackathonName}, hosted by WeMakeDevs with Flagsmith. Twig prepares a preview for human approval. Flagsmith runs the experiment and measures the selected outcome. The team decides which version to roll out. The hackathon signup-form test used simulated visitors.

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
