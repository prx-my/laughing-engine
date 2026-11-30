"use client";

import { useEffect } from "react";

// Every click on something clickable becomes a visit-stats event (visit-stats.tsx), named after
// what it says ("Continue with Google", "Start the test"), with the page it was on and, for
// links, where it goes. Give an element its own name with data-track="…": lists of projects,
// chats and repos do, so each name doesn't become an event of its own.

type Umami = { track: (name: string, data?: Record<string, string>) => Promise<void> };

const CLICKABLE = [
  "[data-track]", "a[href]", "button", "summary",
  'input[type="submit"]', 'input[type="button"]', 'input[type="checkbox"]', 'input[type="radio"]',
  '[role="button"]', '[role="link"]', '[role="tab"]', '[role="menuitem"]', '[role="option"]',
  '[role="switch"]', '[role="checkbox"]', '[role="radio"]',
].join(",");

// Event names stop at 50 characters. Emails and phone numbers (Connections shows the linked
// WhatsApp number) are replaced, so they never reach the stats.
function clean(text: string | null | undefined): string {
  return (text ?? "")
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, "(email)")
    .replace(/\+?\d[\d ().-]{6,}\d/g, "(number)")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 50)
    .trim();
}

// Same-site links: the path. Other sites: host and path. mailto:/tel: and the like: just the kind.
function destination(a: HTMLAnchorElement): string {
  try {
    const url = new URL(a.href, location.href);
    if (url.protocol !== "http:" && url.protocol !== "https:") return url.protocol;
    return url.origin === location.origin ? url.pathname : url.host + url.pathname;
  } catch {
    return "";
  }
}

function nameOf(el: Element, to: string): string {
  const shown = el instanceof HTMLInputElement
    ? el.labels?.[0]?.innerText || el.value
    : (el as HTMLElement).innerText;
  return (
    clean(el.getAttribute("data-track")) ||
    clean(el.getAttribute("aria-label")) ||
    clean(shown) ||
    clean(el.getAttribute("title")) ||
    clean(to ? `Link to ${to}` : `Unnamed ${el.tagName.toLowerCase()}`)
  );
}

export default function ClickStats() {
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      const umami = (window as Window & { umami?: Umami }).umami;
      const el = e.target instanceof Element ? e.target.closest(CLICKABLE) : null;
      if (!umami || !el) return;

      const to = el instanceof HTMLAnchorElement ? destination(el) : "";
      const data: Record<string, string> = {
        page: location.pathname,
        element: el instanceof HTMLAnchorElement ? "link" : el.getAttribute("role") ?? el.tagName.toLowerCase(),
      };
      if (to) data.to = to;
      void umami.track(nameOf(el, to), data);
    };
    // capture phase: a component that stops the click from bubbling still gets counted
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);

  return null;
}
