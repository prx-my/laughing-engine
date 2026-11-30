"use client";

import { useEffect } from "react";

// Umami's recorder (/_t/r.js, ~190 KB) for click heatmaps, 3 s after the page has loaded.
// Not next/script's lazyOnload: that waits for an idle moment, and the animated background
// can keep the page busy enough that it never comes.
export default function HeatmapLoader({ websiteId }: { websiteId: string }) {
  useEffect(() => {
    let timer: number | undefined;
    const load = () => {
      if (document.querySelector('script[src="/_t/r.js"]')) return;
      const script = document.createElement("script");
      script.src = "/_t/r.js";
      script.async = true;
      script.dataset.websiteId = websiteId;
      document.body.appendChild(script);
    };
    const later = () => {
      timer = window.setTimeout(load, 3000);
    };
    if (document.readyState === "complete") later();
    else window.addEventListener("load", later, { once: true });
    return () => {
      window.removeEventListener("load", later);
      window.clearTimeout(timer);
    };
  }, [websiteId]);

  return null;
}
