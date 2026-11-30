"use client";

import { useEffect } from "react";
import { ErrorContent } from "./error";
import "./globals.css";
import "./twig.css";

// Replaces the root layout when it fails, so it brings its own <html>/<body> (and no fog shell).
export default function GlobalError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <html lang="en">
      <body>
        <title>Something went wrong · Twig</title>
        <div className="twig-stage">
          <div className="twig-atmosphere" aria-hidden="true"><div className="ivory-fog-home-fallback" /></div>
          <ErrorContent retry={retry} />
        </div>
      </body>
    </html>
  );
}
