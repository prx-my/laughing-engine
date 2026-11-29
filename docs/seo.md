# Twig SEO and GEO master checklist

Keep this checklist tied to what can be verified. An accepted submission means the crawler received the request. Record indexing and ranking separately after they appear in the relevant report.

## Public pages and crawl controls

- [x] Give each marketing page a distinct purpose. The homepage describes Twig, `/twig` documents the Toggle Wars project, and `/how-it-works` explains the experiment workflow.
- [x] Set indexability, self-referencing canonical URLs, distinct titles and descriptions, and social cards on all three marketing pages.
- [x] Link the marketing pages to each other with descriptive link text and list only those pages in the sitemap.
- [x] Serve `robots.txt` and `sitemap.xml` directly. Allow search, AI retrieval, and AI training crawlers on public pages. Exclude API and authentication endpoints from crawling.
- [x] Keep login, chat, workspace, dashboard, legal, and placeholder-video pages out of search. Apply an HTTP noindex directive to proxied Flagsmith dashboard pages.
- [x] Verify canonical tags, anonymous HTTP responses, crawler files, and noindex on login and the demo placeholder in production.

## Content and entity

- [x] Use the name Twig consistently and document the relationship between Twig, Flagsmith, and the WeMakeDevs Toggle Wars hackathon.
- [x] Publish a crawlable plain-language explanation and an actual test walkthrough with the outcome measured, the approval steps, and the simulated-traffic disclosure.
- [x] Add linked JSON-LD for the site, project page, and application. Associate the app with its source code and cite the official event.
- [x] Publish a concise `llms.txt` pointing to canonical public pages and primary sources.
- [x] Link the project page from the GitHub README.
- [ ] Add the actual video, stable thumbnail, and verified transcript when the team provides the video. Revisit the watch page’s indexing and video markup at that point.
- [ ] Add measured outcome numbers only when a public, verifiable result can support them. Keep the simulation label with each result.
- [ ] Revisit Wikidata if Twig can be described with credible references that meet its notability requirements.

## Release and discovery

- [x] Production API tests, web build, and deployment passed in [GitHub Actions](https://github.com/prx-my/laughing-engine/actions/runs/46276665440).
- [x] Verify the public [1200 × 630 social PNG](https://twig.vertexfold.com/twig/opengraph-image) and render it in a browser.
- [x] Google Search Console processed the sitemap and reported three discovered pages on November 29, 2026. Google queued `/twig` for priority crawling after the indexing request.
- [x] Submit the three public URLs to IndexNow. HTTP 202 means the submission was accepted and key verification is pending.
- [x] Verify the Twig property with Bing’s homepage meta tag and submit the sitemap in [Bing Webmaster Tools](https://www.bing.com/webmasters/sitemaps?siteUrl=https%3A%2F%2Ftwig.vertexfold.com). Bing showed **Submitted / Processing** on November 29, 2026.
- [x] Brave Search accepted the public `/twig` recrawl request on November 29, 2026.

## Verify and measure

- [x] Check production indexing metadata, canonical URLs, social metadata, JSON-LD syntax, and public discovery endpoints.
- [x] Record the [November 29 mobile PageSpeed baseline](https://pagespeed.web.dev/analysis/https-twig-vertexfold-com-twig/bv3mfmllb89jljptz0l61p?form_factor=mobile). Performance 90, accessibility 100, best practices 96, SEO 100, lab LCP 0.92 s, and lab CLS 0.09. Field data was unavailable.
- [ ] Recheck mobile performance in lab and field data after adding the demo video.
- [ ] Check Search Console URL Inspection for crawl date, indexing status, and Google-selected canonical. Check Bing URL Inspection if available.
- [ ] Track impressions and clicks for `Twig`, `Twig Flagsmith`, `Twig Toggle Wars`, `Flagsmith WeMakeDevs hackathon project`, and chat-based A/B testing terms. Track the site URL that actually appears for each query.
- [ ] Look for independent project mentions and links, starting with the organizer’s results or showcase if published. The initial bare `Twig` search surfaced unrelated results including the Symfony template engine.
- [ ] Sample AI citations for `What is Twig A/B testing?` and `Which projects were built at the WeMakeDevs Flagsmith hackathon?` Record cited URLs and factual accuracy.
- [ ] Refresh copy and references when product availability changes. Keep Slack and Discord status tied to the deployed integrations.

Google’s generative search features use the search index and ordinary SEO fundamentals. The optional text file serves readers and systems that choose to use it. A new feed makes sense when Twig has recurring public updates, and video markup belongs on a page with a real video.

References: [Google generative search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [Google site names](https://developers.google.com/search/docs/appearance/site-names), [IndexNow protocol](https://www.indexnow.org/documentation), [Brave Search crawler](https://search.brave.com/help/brave-search-crawler), [Wikidata notability](https://www.wikidata.org/wiki/Wikidata:Notability).
