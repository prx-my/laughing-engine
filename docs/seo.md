# Twig SEO and GEO master checklist

Keep this checklist tied to what can be verified. An accepted submission means the crawler received the request. Record indexing and ranking separately after they appear in the relevant report.

## Public pages and crawl controls

- [x] Give each marketing page a distinct purpose. The homepage describes Twig, `/twig` documents the Toggle Wars project, and `/how-it-works` explains the experiment workflow.
- [x] Set indexability, self-referencing canonical URLs, distinct titles and descriptions, and social cards on all three marketing pages.
- [x] Link the marketing pages to each other with descriptive link text and list only those pages in the sitemap.
- [x] Serve `robots.txt` and `sitemap.xml` directly. Allow search, AI retrieval, and AI training crawlers on public pages. Exclude API and authentication endpoints from crawling.
- [x] Keep login, chat, workspace, dashboard, legal, and placeholder-video pages out of search. Apply an HTTP noindex directive to proxied Flagsmith dashboard pages.
- [ ] Verify redirects, anonymous HTTP responses, canonical tags, crawler files, and noindex behavior on production after deployment.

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

- [ ] Verify the production build and deployment from `main`.
- [ ] Check the rendered social image and ensure its PNG URL is public.
- [ ] Submit the sitemap for `twig.vertexfold.com` in Google Search Console and request indexing for `/twig`.
- [ ] Notify IndexNow about the three public URLs using the publicly hosted verification key. Record the response independently of whether Bing indexes each URL.
- [ ] Check Bing Webmaster Tools for a verified Twig property. Submit the sitemap there if the account can manage it.
- [ ] Check Brave’s first-party URL submission for the project page.

## Verify and measure

- [ ] Validate published HTML, JSON-LD, mobile layout, and public link targets.
- [ ] Establish a mobile performance baseline. Use lab results to diagnose the page and Search Console or CrUX for field data once it is available.
- [ ] Check Search Console URL Inspection for crawl date, indexing status, and Google-selected canonical. Check Bing URL Inspection if available.
- [ ] Track impressions and clicks for `Twig`, `Twig Flagsmith`, `Twig Toggle Wars`, `Flagsmith WeMakeDevs hackathon project`, and chat-based A/B testing terms. Track the site URL that actually appears for each query.
- [ ] Sample AI citations for `What is Twig A/B testing?` and `Which projects were built at the WeMakeDevs Flagsmith hackathon?` Record cited URLs and factual accuracy.
- [ ] Refresh copy and references when product availability changes. Keep Slack and Discord status tied to the deployed integrations.

Google’s generative search features use the search index and ordinary SEO fundamentals. The optional text file serves readers and systems that choose to use it. A new feed makes sense when Twig has recurring public updates, and video markup belongs on a page with a real video.

References: [Google generative search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide), [Google site names](https://developers.google.com/search/docs/appearance/site-names), [IndexNow protocol](https://www.indexnow.org/documentation), [Brave Search crawler](https://search.brave.com/help/brave-search-crawler), [Wikidata notability](https://www.wikidata.org/wiki/Wikidata:Notability).
