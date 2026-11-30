import Script from "next/script";
import ClickStats from "./click-stats";

// Visit stats: Umami, self-hosted next to the app (deploy/compose.yaml). Dashboard at
// https://stats.vertexfold.com. The tracker and its events go through this site (/_t/*,
// next.config.ts). It counts page views, every click (click-stats.tsx), page speed
// (Core Web Vitals) and JavaScript errors. No cookies.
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
      <ClickStats />
    </>
  );
}
