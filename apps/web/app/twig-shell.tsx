"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useRef, useState, useTransition, type ReactNode } from "react";
import IvoryFogBackground from "./ivory-fog-background";

const EXIT_DURATION = 1220;
type Navigation = { navigate: (href: string) => boolean };
const TwigNavigation = createContext<Navigation | null>(null);

function isWorkspace(path: string) {
  return path === "/home" || path.startsWith("/home/") || path === "/new" || path === "/connect";
}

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

export function TwigBrand() {
  return (
    <TwigLink href="/" className="twig-brand">
      <Image
        data-fog-wordmark=""
        className="twig-brand-image"
        src="/twig-wordmark.png"
        alt="Twig"
        width={1192}
        height={360}
        loading="eager"
        unoptimized
      />
      <span className="twig-brand-text" aria-hidden="true">Twig</span>
    </TwigLink>
  );
}

export default function TwigShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const timer = useRef<number | null>(null);
  const scene = useRef<HTMLDivElement>(null);
  const [navigation, setNavigation] = useState<{ from: string; to: string } | null>(null);
  const [pending, startTransition] = useTransition();
  const leaving = navigation?.from === pathname;
  const workspace = isWorkspace(pathname);
  const destination = leaving ? navigation.to : pathname;
  const fogLayout = destination === "/" ? "landing" : destination === "/login" ? "login" : "home";
  const loginScene = pathname === "/login" || fogLayout === "login";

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
    setNavigation({ from: pathname, to: href });
    timer.current = window.setTimeout(() => {
      timer.current = null;
      startTransition(() => {
        router.push(href);
        setNavigation(null);
      });
    }, EXIT_DURATION);
    return true;
  }

  return (
    <TwigNavigation.Provider value={{ navigate }}>
      <div className="twig-stage" data-login-scene={loginScene ? "" : undefined}>
        <div className="twig-atmosphere" aria-hidden="true">
          <IvoryFogBackground layout={fogLayout} />
        </div>
        {!workspace && pathname !== "/" && pathname !== "/login" && (
          <header className="twig-header">
            <TwigLink href="/" className="twig-home-link"><span aria-hidden="true">←</span> Twig</TwigLink>
          </header>
        )}
        <div ref={scene} key={workspace ? "workspace" : pathname} className="twig-scene" data-leaving={leaving ? "true" : undefined}>
          {children}
        </div>
      </div>
    </TwigNavigation.Provider>
  );
}
