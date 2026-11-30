import type { MetadataRoute } from "next";
import { demo } from "@/lib/demo";
import { demoPath, pageUpdated, publicPagePaths, siteUrl } from "@/lib/seo";

export default function sitemap(): MetadataRoute.Sitemap {
  return publicPagePaths.map((path) => ({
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
}
