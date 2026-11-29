import { useEffect, useState } from "react";

const labels = {
  brewing: "Brewing…",
  pouring: "Pouring…",
  serving: "Serving…",
  served: "Served hot",
};

function MokaPot() {
  return (
    <path d="M7 6h10l2 5-2 3 2 6H5l2-6-2-3 2-5Zm0 8h10M11 4h2v2m5 2 4-1-2 4h-1M6 7H4a2 2 0 0 0-2 2v4" />
  );
}

function Cup() {
  return <path d="M5 12h13v5a5 5 0 0 1-5 5h-3a5 5 0 0 1-5-5v-5Zm13 1h2a2 2 0 0 1 0 4h-2M3 24h18" />;
}

export function CoffeeProgress({ complete = false }: { complete?: boolean }) {
  const [phase, setPhase] = useState<keyof typeof labels | null>(complete ? "serving" : "brewing");

  useEffect(() => {
    const next = window.setTimeout(() => setPhase(complete ? "served" : "pouring"), complete ? 650 : 1800);
    const hide = complete ? window.setTimeout(() => setPhase(null), 2450) : undefined;
    return () => {
      window.clearTimeout(next);
      if (hide !== undefined) window.clearTimeout(hide);
    };
  }, [complete]);

  if (!phase) return null;

  return (
    <p className="coffee-progress" data-phase={phase}>
      <svg className="coffee-icon" width="36" height="28" viewBox="0 0 36 28" fill="none" stroke="currentColor"
        strokeWidth="1.35" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {phase === "brewing" ? (
          <>
            <g transform="translate(6 0)"><MokaPot /></g>
            <path d="M8 24h20m-17 0v2m14-2v2" />
            <path className="coffee-flame" d="M16 23c-1.4-1.5.8-2.2 1.1-3.2.1 1.4 2.5 1.6 1.3 3.2" />
            <path className="coffee-steam" d="M23 2c.3-1.2 1.8-.5 2.1-1.4" />
          </>
        ) : phase === "pouring" ? (
          <>
            <g transform="translate(0 1) rotate(28 11 11) scale(.78)"><MokaPot /></g>
            <path className="coffee-stream" pathLength="1" d="M19 9c1.2 2.5 5.5 4.3 6.1 8.1" />
            <g transform="translate(16 7) scale(.8)"><Cup /></g>
          </>
        ) : (
          <g className="coffee-cup">
            <g transform="translate(6 1)">
              <Cup />
              {phase === "served" && <path className="coffee-steam" d="M9 9C6 6.3 12 5.7 9 3m5 5c-2.6-2.2 2.7-3.6 0-6" />}
            </g>
          </g>
        )}
      </svg>
      <span>{labels[phase]}</span>
    </p>
  );
}
