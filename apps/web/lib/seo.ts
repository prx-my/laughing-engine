import type { Metadata } from "next";

export const siteUrl = "https://twig.vertexfold.com";
export const siteName = "Twig";
export const projectPath = "/twig";
export const repositoryUrl = "https://github.com/prx-my/laughing-engine";
export const hackathonName = "Toggle Wars: The Flagsmith Experimentation Hackathon";
export const hackathonUrl = "https://www.wemakedevs.org/hackathons/flagsmith";
export const flagsmithDocsUrl = "https://docs.flagsmith.com/experimentation";
export const projectDescription = "Twig brings Flagsmith A/B testing to chat so marketers and business owners can try website changes and see what works.";
export const publicPagePaths = ["/", projectPath, "/how-it-works"] as const;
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
