import Script from "next/script";
import ClickStats from "./click-stats";

// Visit stats: Umami, self-hosted next to the app (deploy/compose.yaml). Dashboard at
// https://stats.vertexfold.com. The trackers and their events go through this site (/_t/*,
// next.config.ts). They count page views, every click (click-stats.tsx), page speed
// (Core Web Vitals), JavaScript errors and where on the page people click (heatmaps,
// r.js; switched on in Umami's website settings, replays off). No cookies.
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
      {/* heatmaps: ~190 KB, so only once the page is idle */}
      <Script src="/_t/r.js" strategy="lazyOnload" data-website-id={WEBSITE_ID} />
      <ClickStats />
    </>
  );
}
