import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { fetchProjects } from "@/lib/server";
import { TwigLink } from "../twig-shell";
import TwigTitle from "../twig-title";

export const metadata: Metadata = {
  title: "Twig",
  description: "A/B testing for your website.",
};

// The public landing and signed-in project entry share this URL.
export const instant = false;

export default async function Home() {
  const session = await cookies();
  if (session.has("le_session")) {
    const projects = await fetchProjects(session.toString());
    if (!projects) redirect("/auth/logout");
    if (!projects.length) redirect("/login?error=noproject");
    redirect(`/p/${projects[0].slug}`);
  }

  return (
    <main className="twig-hero" aria-labelledby="twig-title">
      <TwigTitle className="twig-wordmark" id="twig-title" text="TWIG" label="Twig" />
      <div className="twig-hero-copy twig-arrive">
        <p>A/B testing for your website.</p>
        <div className="twig-actions">
          <TwigLink href="/how-it-works" className="twig-action">
            How it works <span aria-hidden="true">→</span>
          </TwigLink>
          <TwigLink href="/login" className="twig-home-link">Sign in</TwigLink>
        </div>
      </div>
    </main>
  );
}
