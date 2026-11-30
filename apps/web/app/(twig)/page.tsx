import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import JsonLd from "@/components/json-ld";
import { publicMetadata, siteName, siteUrl, twigApp } from "@/lib/seo";
import { fetchProjects } from "@/lib/server";
import { socialPreviewImage } from "@/lib/social-metadata";
import { TwigLink } from "../twig-shell";
import TwigTitle from "../twig-title";

const description = "Twig lets you test changes to a website or store from chat. Preview a change, run an A/B test with Flagsmith, and decide what to roll out.";
export const metadata = {
  ...publicMetadata(
    "/",
    "Twig | A/B testing for websites and stores",
    description,
    socialPreviewImage("home", "Twig homepage with the TWIG title over a sandy brown background."),
    ["A/B testing for websites and stores", "chat-based A/B testing"],
  ),
  verification: { other: { "msvalidate.01": "A6B0EFFACAC93BC8CF9A0147BE5836AD" } },
};

// The public landing and signed-in project entry share this URL.
export const instant = false;

export default async function Home() {
  const session = await cookies();
  if (session.has("le_session")) {
    const projects = await fetchProjects(session.toString());
    if (!projects) redirect("/auth/logout");
    if (!projects.length) redirect("/home");
    redirect(`/home/${projects[0].slug}`);
  }

  return (
    <main className="twig-hero" aria-labelledby="twig-title">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@graph": [
          {
            "@type": "WebSite",
            "@id": `${siteUrl}/#website`,
            name: siteName,
            alternateName: "Twig A/B testing",
            url: `${siteUrl}/`,
            description,
            inLanguage: "en",
            about: { "@id": twigApp["@id"] },
          },
          twigApp,
        ],
      }} />
      <header className="twig-landing-header twig-arrive">
        <TwigLink href="/login" className="twig-text-link twig-header-action">Sign in</TwigLink>
      </header>
      <TwigTitle
        className="twig-hero-title"
        id="twig-title"
        text="TWIG"
        tone="ivory"
      />
      <div className="twig-hero-copy twig-arrive">
        <p>Design experiments, refine decisions, and shape better outcomes with a calm, premium workflow.</p>
        <div className="twig-actions">
          <TwigLink href="/home" className="twig-action">Get started</TwigLink>
          <TwigLink href="/how-it-works" className="twig-text-link">How it works</TwigLink>
        </div>
      </div>
    </main>
  );
}
