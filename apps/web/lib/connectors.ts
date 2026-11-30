export const connectors = {
  github: {
    name: "GitHub",
    icon: "/brand/github.svg",
    summary: "Work on your site’s code and preview changes.",
    description: "Connect GitHub to bring a website repository into Twig. Twig works in its own branch, so you can review every change before it reaches your live site.",
    uses: ["Turn a repository into a Twig project.", "Review changes to copy, layouts, and signup flows before you publish."],
  },
  whatsapp: {
    name: "WhatsApp",
    icon: "/brand/twig-brief/whatsapp.svg",
    summary: "Request changes and approve tests from your phone.",
    description: "Link your number to carry on a Twig conversation in WhatsApp. You can ask for a website change, review before-and-after previews, and approve a test from the same chat.",
    uses: ["Send a change request when you’re away from your computer.", "Review previews, approve tests, and ask Twig for updates in chat."],
  },
  slack: {
    name: "Slack",
    icon: "/brand/twig-brief/slack.svg",
    summary: "Review site changes in a Slack DM.",
    description: "Add Twig to your Slack workspace and work with it in a direct message. Slack will ask you to approve the install, then open the Twig conversation so you can send Hi.",
    uses: ["Request website changes and get before-and-after previews in Slack.", "Approve a test or ask for another edit from the conversation."],
  },
  discord: {
    name: "Discord",
    icon: "/brand/twig-brief/discord.svg",
    summary: "Request changes with the /twig command.",
    description: "Add the Twig bot to your Discord server. Once connected, open its conversation and run /twig with Hi in the change field to say hello.",
    uses: ["Use /twig to ask for a change in a channel the bot can access.", "See previews and approve tests in Discord."],
  },
  shopify: {
    name: "Shopify",
    icon: "/brand/twig-brief/shopify.svg",
    summary: "Preview and test changes to your storefront.",
    description: "Connect your Shopify store and enable the Twig app embed. You can review a storefront change privately and decide when approved changes reach visitors.",
    uses: ["Test new storefront copy, calls to action, or layouts.", "Preview a variation privately before running an experiment."],
  },
  wordpress: {
    name: "WordPress",
    icon: "/brand/twig-brief/wordpress.svg",
    summary: "Preview and publish changes to a WordPress site.",
    description: "Install the Twig plugin on your WordPress site to connect it to Twig. The plugin creates a private theme preview, and an approved change can be published to the live site.",
    uses: ["See theme changes before visitors do.", "Try changes to a landing page, signup form, or site navigation."],
  },
  flagsmith: {
    name: "Flagsmith",
    icon: "/brand/flagsmith.svg",
    summary: "Run experiments and measure how variants perform.",
    description: "Twig uses a managed Flagsmith connection to serve A/B test variants and collect results. It’s ready to use when you start an experiment.",
    uses: ["Compare the original page and a new variant with real visitors.", "Review experiment results in Twig before choosing a winner."],
  },
  vercel: {
    name: "Vercel",
    icon: "/vercel.svg",
    summary: "Get a live preview link for each change.",
    description: "Install the Twig Bot integration on your Vercel account or team. Twig uses the Vercel project linked to each GitHub repository, or creates one so Vercel can build live previews.",
    uses: ["Open and share a live preview of a change.", "Review the branch build before approving changes to your live site."],
  },
} as const;

export type ConnectorId = keyof typeof connectors;
export const connectorIds = Object.keys(connectors) as ConnectorId[];

export function isConnectorId(value: string): value is ConnectorId {
  return Object.hasOwn(connectors, value);
}
