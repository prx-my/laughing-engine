# Twig SEO and GEO master checklist

Keep this checklist tied to what can be verified. An accepted submission means the crawler received the request. Record indexing and ranking separately after they appear in the relevant report.

## Public pages and crawl controls

- [x] Give each marketing page a distinct purpose. The homepage describes Twig, `/twig` documents the Toggle Wars project, and `/how-it-works` explains the experiment workflow.
- [x] Set indexability, self-referencing canonical URLs, distinct titles and descriptions, and social cards on all three marketing pages.
- [x] List the three marketing pages and the dedicated demo watch page in the sitemap. The homepage links to the workflow page, and the repository README links to the project page.
- [x] Serve `robots.txt` and `sitemap.xml` directly. Allow search, AI retrieval, and AI training crawlers on public pages. Exclude API and authentication endpoints from crawling.
- [x] Keep login, chat, workspace, dashboard, and legal pages out of search. Apply an HTTP noindex directive to proxied Flagsmith dashboard pages.
- [x] Verify canonical tags, anonymous HTTP responses, crawler files, and noindex on login in production.
- [x] Name search, AI search and AI assistant crawlers in `robots.txt` (Googlebot, Bingbot, OAI-SearchBot, ChatGPT-User, GPTBot, ClaudeBot, Claude-SearchBot, PerplexityBot and others), all allowed on public pages. Cloudflare's managed robots.txt stays off: it would add AI-training blocks.
- [x] Cloudflare lets every crawler through (checked November 30 as GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Googlebot and Bingbot: 200 on every public page). Crawler Hints is on, so Cloudflare sends IndexNow pings when pages change.
- [x] Give each public page a `lastmod` in the sitemap (`pageUpdated` in `lib/seo.ts`; bump only the page you change) and its own keywords on top of the shared list.

## Content and entity

- [x] Use the name Twig consistently and document the relationship between Twig, Flagsmith, and the WeMakeDevs Toggle Wars hackathon.
- [x] Retain the public project page’s original workflow copy and simulated-traffic disclosure.
- [x] Add linked JSON-LD for the site, project page, and application. Associate the app with its source code and cite the official event. The November 30 deployment removed the online event's rich-result markup, and Google's live test no longer reports the event issue.
- [x] One shared app entity (`twigApp` in `lib/seo.ts`) on the homepage and project page, with features, screenshots, the source code and, on `/twig`, the four team members. `/how-it-works` has HowTo markup from the same steps the page shows, and the demo video lists its chapters as Clip key moments.
- [x] GitHub repository: description, homepage and topics set so the repo shows up for A/B testing, Flagsmith and chat-bot searches.
- [ ] Add a LICENSE file if Twig should count as open source; without one the code is public but not licensed for reuse.
- [ ] Upload `apps/web/public/brand/twig-social-preview.jpg` as the repository's social preview (Settings → General; GitHub has no API for it).
- [x] Publish a concise `llms.txt` pointing to canonical public pages and primary sources.
- [x] Link the project page from the GitHub README.
- [x] Add the demo’s verified thumbnail, duration, upload timestamp, and VideoObject markup. Include the dedicated watch page in the sitemap with a video entry and add a text walkthrough from the published chapters.
- [ ] Review and publish accessible captions or a full visual transcript with the video owner. YouTube’s automatic transcript is mostly music cues and omits the on-screen workflow.
- [ ] Add measured outcome numbers only when a public, verifiable result can support them. Keep the simulation label with each result.
- [ ] Revisit Wikidata if Twig can be described with credible references that meet its notability requirements.

## Release and discovery

- [x] Production API tests, web build, and deployment passed in [GitHub Actions](https://github.com/prx-my/laughing-engine/actions/runs/46276665440).
- [x] Verify the public [1200 × 630 social PNG](https://twig.vertexfold.com/twig/opengraph-image) and render it in a browser.
- [x] Google Search Console processed the sitemap and reported three discovered pages on November 29, 2026. Google queued `/twig` for priority crawling after the indexing request.
- [x] Submit the three public URLs to IndexNow. HTTP 202 means the submission was accepted and key verification is pending.
- [x] Verify Twig’s property and submit the sitemap to [Bing Webmaster Tools](https://www.bing.com/webmasters/sitemaps?siteUrl=https%3A%2F%2Ftwig.vertexfold.com). On November 30, Bing marked the sitemap **Success** with three URLs discovered and separately accepted a direct request to index `/twig`.
- [x] Request Google indexing for the demo watch page. On November 30, Search Console accepted `/twig/video` into its priority crawl queue.
- [ ] Confirm the demo watch page has been indexed and the video appears in the video indexing report.
- [x] Brave Search accepted the public `/twig` recrawl request on November 29, 2026.

## Verify and measure

- [x] Check production indexing metadata, canonical URLs, social metadata, JSON-LD syntax, and public discovery endpoints.
- [x] Record the [November 29 mobile PageSpeed baseline](https://pagespeed.web.dev/analysis/https-twig-vertexfold-com-twig/bv3mfmllb89jljptz0l61p?form_factor=mobile). Performance 90, accessibility 100, best practices 96, SEO 100, lab LCP 0.92 s, and lab CLS 0.09. Field data was unavailable.
- [x] Recheck mobile performance after adding the demo video. The [November 30 mobile report](https://pagespeed.web.dev/analysis/https-twig-vertexfold-com-twig/cbeemrpvaru9waqno4vrd3?form_factor=mobile) scored 65 performance, 100 accessibility, 96 best practices, and 100 SEO. Lab LCP was 5.5 s and CLS was 0. PageSpeed had no field data. The YouTube player transferred 866.6 KiB of JavaScript, with 542.6 KiB estimated unused during the initial load.
- [ ] Evaluate loading the YouTube player on interaction on `/twig`, then rerun the same mobile test. Keep the dedicated watch page's player and video markup available for video discovery.
- [x] Check Search Console and Bing URL Inspection. On November 30, Google returned `/twig` for **Twig Flagsmith** even though URL Inspection still showed it as unknown. Bing still showed **Not discovered** and recorded the earlier indexing request. The portfolio case study also remained unknown to Google after its priority crawl request.
- [ ] Track impressions and clicks for `Twig`, `Twig Flagsmith`, `Twig Toggle Wars`, `Flagsmith WeMakeDevs hackathon project`, and chat-based A/B testing terms. Track the site URL that actually appears for each query.
- [ ] Look for independent project mentions and links, starting with the organizer’s results or showcase. On November 30, the [organizer’s schedule](https://www.wemakedevs.org/hackathons/flagsmith/schedule) still listed results as forthcoming. Search surfaced a ClawdBytes summary, but its page could not be verified as a direct backlink.
- [ ] Sample AI citations for `What is Twig A/B testing?` and `Which projects were built at the WeMakeDevs Flagsmith hackathon?` Record cited URLs and factual accuracy. An early Google AI Overview for `Twig Flagsmith` answered about Symfony's Twig templates despite showing the official product page as a web result.
- [ ] Refresh copy and references when product availability changes. Keep Slack and Discord status tied to the deployed integrations.

Google’s generative search features use the search index and ordinary SEO fundamentals. The optional text file serves readers and systems that choose to use it. A new feed makes sense when Twig has recurring public updates, and video markup belongs on a page with a real video.

References: [Google generative search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [Google site names](https://developers.google.com/search/docs/appearance/site-names), [IndexNow protocol](https://www.indexnow.org/documentation), [Brave Search crawler](https://search.brave.com/help/brave-search-crawler), [Wikidata notability](https://www.wikidata.org/wiki/Wikidata:Notability).
