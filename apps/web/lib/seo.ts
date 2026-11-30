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
export const indexNowKeyPath = "/indexnow-key.txt";

const defaultPublicImage = {
  url: `${projectPath}/opengraph-image`,
  width: 1200,
  height: 630,
  alt: "Twig — website A/B testing from chat",
};

export function publicMetadata(
  path: (typeof publicPagePaths)[number],
  title: string,
  description: string,
  image = defaultPublicImage,
): Metadata {
  return {
    title,
    description,
    alternates: { canonical: path },
    robots: { index: true, follow: true, "max-image-preview": "large" },
    openGraph: { title, description, url: path, siteName, type: "website", images: [image] },
    twitter: { card: "summary_large_image", title, description, images: [image] },
  };
}
