"use client";

import { useSyncExternalStore, type ReactNode } from "react";
import TwigTitle from "./twig-title";
import "./lost-branch.css";

// The 404 and error pages: a twig grows, forks like an A/B test, and the branch you
// asked for (`lost`, the URL by default) dead-ends and drops its leaf. Pure CSS, still under reduced motion.
export default function LostBranch({ eyebrow, title, lost, children }: {
  eyebrow: string;
  title: string;
  lost?: string;
  children: ReactNode;
}) {
  // The 404 is prerendered once (as /_not-found), so the URL asked for is only known in the browser;
  // the server snapshot keeps hydration matching, then the real path fills in before the label fades up.
  const here = useSyncExternalStore(subscribe, () => readable(location.pathname), () => "");
  lost ??= here || "this page";

  return (
    <main className="lost-branch" aria-labelledby="lost-branch-title">
      <svg className="lost-branch-art" viewBox="0 0 320 210" role="img" aria-label={`A twig that forks: one branch grows to home, the other, ${lost}, breaks off.`}>
        <defs>
          <linearGradient id="lost-branch-leaf" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#f2d9a4" />
            <stop offset="0.55" stopColor="#c99a5c" />
            <stop offset="1" stopColor="#94683a" />
          </linearGradient>
        </defs>
        <g className="lost-branch-tree">
          <path className="lost-branch-stem lost-branch-trunk" pathLength={1} d="M160 206 C157 180 164 150 160 122" />
          <path className="lost-branch-stem lost-branch-live" pathLength={1} d="M160 122 C151 95 124 72 94 50" />
          <path className="lost-branch-stem lost-branch-spur" pathLength={1} d="M128 80 C125 70 128 61 135 54" />
          <path className="lost-branch-stem lost-branch-dead" pathLength={1} d="M160 122 C176 104 199 96 220 86" />
          <path className="lost-branch-snap" d="M224 80 L218 92 M229 84 L224 94" />
          <g transform="translate(94 50)">
            <g className="lost-branch-leaf lost-branch-leaf-live">
              <Leaf angle={-142} />
            </g>
          </g>
          <circle className="lost-branch-bud" cx="135.5" cy="53" r="3.2" />
          <g transform="translate(220 86)">
            <g className="lost-branch-leaf lost-branch-leaf-fall">
              <Leaf angle={-28} />
            </g>
          </g>
        </g>
        <text className="lost-branch-label lost-branch-label-live" x="64" y="30">home</text>
        <text className="lost-branch-label lost-branch-label-dead" x="228" y="70">{lost.length > 16 ? `${lost.slice(0, 15)}…` : lost}</text>
      </svg>
      <p className="lost-branch-eyebrow twig-arrive">{eyebrow}</p>
      <TwigTitle id="lost-branch-title" className="lost-branch-title" text={title} tone="ink" />
      <div className="lost-branch-copy twig-arrive">{children}</div>
    </main>
  );
}

function Leaf({ angle }: { angle: number }) {
  return (
    <g transform={`rotate(${angle})`}>
      <path d="M0 0 C6 -9 19 -9 27 0 C19 9 6 9 0 0 Z" fill="url(#lost-branch-leaf)" />
      <path d="M2 0 L23 0" stroke="#7a5230" strokeWidth="0.9" strokeLinecap="round" opacity="0.55" />
    </g>
  );
}

const subscribe = () => () => {};

// "/caf%C3%A9" reads as "/café"; a malformed escape stays as typed
function readable(path: string) {
  try {
    return decodeURI(path);
  } catch {
    return path;
  }
}
