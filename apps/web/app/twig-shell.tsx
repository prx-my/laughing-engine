"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import IvoryFogBackground from "./ivory-fog-background";

export function TwigLink({ href, className, children }: { href: string; className?: string; children: ReactNode }) {
  return <Link href={href} className={className}>{children}</Link>;
}

export default function TwigShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="twig-stage">
      <div className="twig-atmosphere" aria-hidden="true"><IvoryFogBackground /></div>
      {pathname !== "/" && (
        <header className="twig-header">
          <TwigLink href="/" className="twig-home-link"><span aria-hidden="true">←</span> Twig</TwigLink>
        </header>
      )}
      <div className="twig-scene">{children}</div>
    </div>
  );
}
