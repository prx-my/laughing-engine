"use client";

import { useEffect } from "react";

export default function TwigFavicon() {
  useEffect(() => {
    const icon = document.querySelector<HTMLLinkElement>("#twig-favicon");
    if (!icon) return;

    const theme = window.matchMedia("(prefers-color-scheme: dark)");
    const fallback = icon.href;

    const update = () => {
      icon.type = "image/svg+xml";
      icon.sizes.add("any");
      icon.href = theme.matches ? "/twig-icon-dark.svg?v=2" : "/twig-icon-light.svg?v=4";
    };
    update();
    theme.addEventListener("change", update);

    return () => {
      theme.removeEventListener("change", update);
      icon.removeAttribute("type");
      icon.removeAttribute("sizes");
      icon.href = fallback;
    };
  }, []);

  return null;
}
