"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useRef, useState, useTransition, type ReactNode } from "react";
import IvoryFogBackground from "./ivory-fog-background";

const EXIT_DURATION = 1220;
type Navigation = { navigate: (href: string) => boolean };
const TwigNavigation = createContext<Navigation | null>(null);

export function TwigLink({ href, className, children }: { href: string; className?: string; children: ReactNode }) {
  const navigation = useContext(TwigNavigation);

  return (
    <Link href={href} className={className} onNavigate={(event) => {
      if (navigation?.navigate(href)) event.preventDefault();
    }}>
      {children}
    </Link>
  );
}

export default function TwigShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const timer = useRef<number | null>(null);
  const scene = useRef<HTMLDivElement>(null);
  const [leaving, setLeaving] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
  }, []);

  function navigate(href: string) {
    if (href === pathname || timer.current !== null || pending) return true;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return false;

    const heading = scene.current?.querySelector<HTMLElement>(".twig-title-sweep");
    if (heading) {
      heading.style.setProperty("--twig-exit-edge", getComputedStyle(heading).getPropertyValue("--twig-reveal-edge"));
    }
    setLeaving(pathname);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      startTransition(() => {
        router.push(href);
        setLeaving(null);
      });
    }, EXIT_DURATION);
    return true;
  }

  return (
    <TwigNavigation.Provider value={{ navigate }}>
      <div className="twig-stage" data-fog-scene>
        <div className="twig-atmosphere" aria-hidden="true">
          <IvoryFogBackground />
        </div>
        {pathname !== "/" && (
          <header className="twig-header">
            <TwigLink href="/" className="twig-home-link"><span aria-hidden="true">←</span> Twig</TwigLink>
          </header>
        )}
        <div ref={scene} key={pathname} className="twig-scene" data-leaving={leaving === pathname ? "true" : undefined}>
          {children}
        </div>
      </div>
    </TwigNavigation.Provider>
  );
}
