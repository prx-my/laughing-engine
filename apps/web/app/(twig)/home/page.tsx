import type { Metadata } from "next";
import { TwigLink } from "../../twig-shell";

export const metadata: Metadata = { title: "Home · Twig" };

export default function TwigHome() {
  return (
    <div className="twig-home-layout">
      <aside className="twig-home-sidebar" aria-label="Sidebar">
        <TwigLink href="/" className="twig-brand">Twig</TwigLink>
      </aside>
      <main className="twig-home-content" aria-labelledby="twig-home-title">
        <h1 id="twig-home-title" className="twig-arrive">Home</h1>
      </main>
    </div>
  );
}
