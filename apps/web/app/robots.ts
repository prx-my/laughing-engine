import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/seo";

// the WordPress plugin download is public, so AI tools can fetch it like any other link
const rules = { allow: ["/", "/api/wordpress/plugin.zip"], disallow: ["/api/", "/auth/"] };

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      { userAgent: "*", ...rules },
      // Named on purpose: search, AI search and AI assistants may all read and cite the public pages.
      {
        userAgent: [
          "Googlebot", "Google-Extended", "Bingbot", "Applebot", "Applebot-Extended", "DuckDuckBot", "YandexBot",
          "OAI-SearchBot", "ChatGPT-User", "GPTBot", "ClaudeBot", "Claude-SearchBot", "Claude-User",
          "PerplexityBot", "Perplexity-User", "Meta-ExternalAgent", "Amazonbot", "CCBot", "cohere-ai",
          "MistralAI-User", "Bravebot", "Twitterbot", "LinkedInBot", "facebookexternalhit", "Slackbot", "Discordbot",
        ],
        ...rules,
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
    host: siteUrl,
  };
}
