import type { Metadata } from "next";

export const siteUrl = "https://twig.vertexfold.com";
export const siteName = "Twig";
export const projectPath = "/twig";
export const demoPath = `${projectPath}/video` as const;
export const repositoryUrl = "https://github.com/prx-my/laughing-engine";
export const writeupUrl = "https://dev.to/prxmy/we-built-an-ab-testing-agent-you-can-text-and-taught-it-not-to-overclaim-5fk2";
export const hackathonName = "Toggle Wars: The Flagsmith Experimentation Hackathon";
export const hackathonUrl = "https://www.wemakedevs.org/hackathons/flagsmith";
export const flagsmithDocsUrl = "https://docs.flagsmith.com/experimentation";
export const projectDescription = "Flagsmith runs the experiments. Twig connects it to the messaging apps and website platforms businesses already use, so anyone can start an A/B test with a message.";
export const publicPagePaths = ["/", projectPath, "/how-it-works", demoPath] as const;
type PublicPath = (typeof publicPagePaths)[number];
// when each page's content last changed (sitemap lastmod); bump only the page you change
export const pageUpdated: Record<PublicPath, string> = {
  "/": "2026-11-30",
  [projectPath]: "2026-12-06",
  "/how-it-works": "2026-11-30",
  [demoPath]: "2026-12-06",
};
export const indexNowKeyPath = "/indexnow-key.txt";

// the searches Twig should come up for; pages add their own in front
export const keywords = [
  "Twig", "A/B testing", "A/B testing tool", "split testing", "website A/B testing", "A/B testing from chat",
  "Shopify A/B testing", "WordPress A/B testing", "WhatsApp", "Slack", "Discord", "Flagsmith",
  "Flagsmith experimentation", "feature flags", "experimentation", "conversion rate optimization", "AI agent",
  "Toggle Wars", "WeMakeDevs",
];

// Twig itself, the same JSON-LD entity on every page that describes it
export const twigApp = {
  "@type": "WebApplication",
  "@id": `${siteUrl}/#twig`,
  name: siteName,
  alternateName: ["Twig A/B testing", "Twig A/B testing agent", "Twig for Flagsmith"],
  url: `${siteUrl}/`,
  description: projectDescription,
  // "Twig" is also a PHP template engine; tell search and AI engines which one this is
  disambiguatingDescription: "Twig is a chat-based website A/B testing app built on Flagsmith for the Toggle Wars hackathon. It is not the Twig PHP template engine.",
  applicationCategory: "BusinessApplication",
  applicationSubCategory: "A/B testing",
  operatingSystem: "Web browser",
  featureList: [
    "Ask for a website change in plain words from the web app, WhatsApp, Slack or Discord",
    "Review before and after screenshots of the change before anything goes live",
    "Run the A/B test with Flagsmith after you approve it",
    "Read the results in plain language, including when it is too close to call",
    "Roll out the winning version and remove the losing one from the code",
    "Works with Git repositories, Shopify stores and WordPress sites",
  ],
  keywords: keywords.join(", "),
  image: `${siteUrl}${projectPath}/opengraph-image`,
  screenshot: ["workspace-home", "new-project", "connections"].map((name) => `${siteUrl}/brand/twig-${name}-preview.jpg`),
  sameAs: [repositoryUrl, writeupUrl],
  subjectOf: [{
    "@type": "SocialMediaPosting",
    name: "Twig launch post on X",
    url: "https://x.com/_prxmy/status/2127296671000485979",
    author: { "@type": "Person", name: "Prakhar", url: "https://x.com/_prxmy" },
  }, {
    "@type": "SoftwareSourceCode",
    name: "Twig source code",
    codeRepository: repositoryUrl,
    url: repositoryUrl,
    programmingLanguage: ["TypeScript", "Python"],
  }],
};

const defaultPublicImage = {
  url: `${projectPath}/opengraph-image`,
  width: 1200,
  height: 630,
  alt: "Twig — website A/B testing from chat",
};

export function publicMetadata(
  path: PublicPath,
  title: string,
  description: string,
  image = defaultPublicImage,
  pageKeywords: string[] = [],
): Metadata {
  return {
    title,
    description,
    keywords: [...pageKeywords, ...keywords],
    // the Markdown versions AI tools can read instead of the HTML
    alternates: { canonical: path, types: { "text/markdown": path === demoPath ? `${demoPath}/transcript.md` : "/twig/evaluate.md", "text/plain": "/llms.txt", "application/json": "/evaluation.json" } },
    robots: { index: true, follow: true, "max-image-preview": "large" },
    openGraph: { title, description, url: path, siteName, type: "website", images: [image] },
    twitter: { card: "summary_large_image", title, description, images: [image] },
  };
}
