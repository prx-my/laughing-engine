import type { ReactNode } from "react";

export default function TwigTitle({ text, id, className, tone = "gold" }: {
  text: ReactNode;
  id: string;
  className: string;
  tone?: "gold" | "ivory" | "ink";
}) {
  return (
    <h1 id={id} className={className}>
      <span className="twig-title-sweep">
        <span className={`twig-${tone} twig-title-ink`}>{text}</span>
        <span className="twig-title-halo" aria-hidden="true">{text}</span>
      </span>
    </h1>
  );
}
