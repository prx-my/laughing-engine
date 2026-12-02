import Script from "next/script";
import ClickStats from "./click-stats";
import HeatmapLoader from "./heatmap-loader";

// Visit stats: the shared, self-hosted Umami at https://stats.prxmy.in (docs/stats.md). The
// trackers and their events go through this site (/_t/*, answered by a Cloudflare Worker; the
// next.config.ts rewrites are a fallback). They count page views, every click (click-stats.tsx), page speed
// (Core Web Vitals), JavaScript errors and where on the page people click (heatmaps,
// heatmap-loader.tsx; switched on in Umami's website settings, replays off). No cookies.
const WEBSITE_ID = "190f876e-5809-4ef1-b90e-71cb90e0cc80";

export default function VisitStats() {
  // `next dev` on a laptop would count teammates; data-domains also skips any other host.
  if (process.env.NODE_ENV !== "production") return null;
  return (
    <>
      <Script
        src="/_t/s.js"
        strategy="afterInteractive"
        data-website-id={WEBSITE_ID}
        data-domains="twig.vertexfold.com"
        data-performance="true"
        data-errors="true"
      />
      <HeatmapLoader websiteId={WEBSITE_ID} />
      <ClickStats />
    </>
  );
}
