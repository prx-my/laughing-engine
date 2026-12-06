import type { MetadataRoute } from "next";
import { demo } from "@/lib/demo";
import { demoPath, pageUpdated, publicPagePaths, siteUrl } from "@/lib/seo";

// the files written for AI tools, listed so crawlers find them without following links
const aiFiles = ["/llms.txt", "/evaluation.json", "/twig/evaluate.md", `${demoPath}/transcript.md`];

export default function sitemap(): MetadataRoute.Sitemap {
  const pages: MetadataRoute.Sitemap = publicPagePaths.map((path) => ({
    url: `${siteUrl}${path}`,
    lastModified: pageUpdated[path],
    ...(path === demoPath && {
      videos: [{
        title: demo.name,
        description: demo.description,
        thumbnail_loc: demo.thumbnailUrl,
        player_loc: demo.embedUrl,
        publication_date: demo.uploadDate,
      }],
    }),
  }));
  return [...pages, ...aiFiles.map((path) => ({ url: `${siteUrl}${path}`, lastModified: "2026-12-06" }))];
}
