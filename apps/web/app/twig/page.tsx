import Image from "next/image";
import Link from "next/link";
import JsonLd from "@/components/json-ld";
import {
  flagsmithDocsUrl, hackathonUrl as eventUrl, projectDescription,
  projectPath, publicMetadata, repositoryUrl as sourceUrl, siteUrl, twigApp,
} from "@/lib/seo";
import DemoPreview from "./demo-preview";
import "./page.css";
import "./bento.css";
import LaunchPost from "./launch-post";
import { xPostUrl } from "@/lib/evaluation";

const appUrl = `${siteUrl}/`;
const projectUrl = `${siteUrl}${projectPath}`;
const title = "Twig | Toggle Wars Flagsmith Hackathon Project";
const external = { target: "_blank", rel: "noopener noreferrer" } as const;
const assetPath = "/brand/twig-brief";

export const metadata = publicMetadata(
  projectPath,
  title,
  "Twig is a chat-based A/B testing app built for the WeMakeDevs and Flagsmith Toggle Wars hackathon. See how Twig brings Flagsmith experiments into chat.",
  undefined,
  ["Toggle Wars hackathon project", "Flagsmith hackathon", "WeMakeDevs hackathon"],
);

const integrations = [
  { label: "Website platforms", brands: ["Shopify", "WordPress", "Git"] },
  { label: "Chat", brands: ["WhatsApp", "Slack", "Discord"] },
];

// where to try each one
const tryLinks: Record<string, string> = {
  Shopify: "/connect",
  WordPress: "/api/wordpress/plugin.zip",
  Git: "/connect",
  WhatsApp: "https://wa.me/918178465273",
  Slack: "/auth/slack",
  Discord: "/auth/discord",
};

const people = [
  { name: "Prakhar", icon: "prakhar.svg", portfolio: "https://prxmy.in", resume: "https://www.prxmy.in/resume.pdf", github: "prx-my", linkedin: "prxmy", x: "_prxmy", email: "prakhar06.work@gmail.com" },
  { name: "Medhansh", icon: "medhansh.svg", portfolio: "https://medhanshk.me", resume: "https://medhanshk.me/resume", github: "Medhansh-741", linkedin: "medhansh-kapoor", x: "medhansh541", email: "medhansh541@gmail.com" },
  { name: "Shrey", icon: "shrey.png", portfolio: "https://folio-temp-one.vercel.app/", resume: "https://www.prxmy.in/shrey/resume.pdf", github: "MrPanda009", linkedin: "shrey-singh-70898237b", x: "MrPanda009w", email: "shrey33005@gmail.com" },
  { name: "Shreyas", icon: "shreyas-custom.png", portfolio: "https://shreyas-opal.vercel.app/", resume: "https://www.prxmy.in/shreyas/resume.pdf", github: "shryssssss-maker", linkedin: "shreyas-singh-bbbb20384", x: "shrysss3", email: "shreyassingh265@gmail.com" },
];

const iconPaths = {
  github: "M9 19c-4.3 1.4-4.3-2.5-6-3m12 6v-3.9a3.4 3.4 0 0 0-.9-2.6c3-.3 6.2-1.5 6.2-7A5.4 5.4 0 0 0 19 4.8 5 5 0 0 0 18.9 1S17.7.7 15 2.5a13.3 13.3 0 0 0-7 0C5.3.7 4.1 1 4.1 1A5 5 0 0 0 4 4.8a5.4 5.4 0 0 0-1.5 3.8c0 5.4 3.3 6.6 6.3 7A3.4 3.4 0 0 0 8 18.2V22",
  linkedin: "M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6ZM2 9h4v12H2zM4 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z",
  mail: "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm18 2-10 7L2 6",
  x: "M4 3h4l12 18h-4L4 3Zm16 0-7 8m-2 2-7 8",
  external: "M7 17 17 7M7 7h10v10",
  toggle: "M8 6h8a6 6 0 0 1 0 12H8A6 6 0 0 1 8 6Zm8 3a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z",
  flag: "M4 22V3m0 1c6-5 10 5 16 0v11c-6 5-10-5-16 0",
};

function Icon({ name, className }: { name: keyof typeof iconPaths; className?: string }) {
  return (
    <svg aria-hidden="true" className={className} width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d={iconPaths[name]} />
    </svg>
  );
}

export default function TwigBrief() {
  return (
    <div className="brief-page" id="top">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@graph": [
          {
            "@type": "WebPage",
            "@id": `${projectUrl}#webpage`,
            url: projectUrl,
            name: title,
            isPartOf: { "@id": `${siteUrl}/#website` },
            mainEntity: { "@id": `${siteUrl}/#twig` },
          },
          {
            ...twigApp,
            author: people.map((person) => ({
              "@type": "Person",
              name: person.name,
              url: person.portfolio,
              sameAs: [`https://github.com/${person.github}`, `https://www.linkedin.com/in/${person.linkedin}/`, `https://x.com/${person.x}`],
            })),
          },
        ],
      }} />
      <a href="#main" className="brief-skip">Skip to content</a>
      <header className="brief-masthead brief-width">
        <a href="#top" className="brief-brand" aria-label="Twig, top of page">
          <Image src="/twig-icon-light.svg" width={32} height={32} alt="" />
          Twig
        </a>
        <nav aria-label="Project navigation" className="brief-navigation">
          <a href="#overview">Overview</a>
          <a href="#launch">Launch</a>
          <a href="#demo">Demo</a>
          <a href="#hackathon">Hackathon</a>
          <a href="#team">Team</a>
          <a href={sourceUrl} {...external}>Repository</a>
          <a href={appUrl} {...external} className="brief-navAction">Open Twig</a>
        </nav>
      </header>

      <main id="main" className="brief-width">
        <div className="brief-opening">

          <section id="launch" className="brief-launch" aria-labelledby="launch-title">
            <div className="brief-sectionHeading">
              <h2 id="launch-title">Launch post</h2>
              <a href={xPostUrl} {...external} className="brief-fullScreen">Open on X</a>
            </div>
            <LaunchPost url={xPostUrl} />
            <p className="brief-launchNote">Live from X: likes, reposts and replies update on every visit.</p>
          </section>

          <section id="demo" className="brief-demo" aria-labelledby="demo-title">
            <div className="brief-sectionHeading">
              <h2 id="demo-title">Project demo</h2>
              <Link href="/twig/video" className="brief-fullScreen">Full screen</Link>
            </div>
            <DemoPreview />
          </section>

          <section className="brief-channels" aria-labelledby="channels-title">
            <div className="brief-sectionHeading">
              <h2 id="channels-title">Works with</h2>
              <Link href="/connect" className="brief-fullScreen">Connect yours</Link>
            </div>
            <dl className="brief-integrations">
              {integrations.map(({ label, brands }) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>
                    {brands.map((brand) => (
                      <a className="brief-integration" key={brand} href={tryLinks[brand]} aria-label={`Try Twig with ${brand}`}>
                        <Image src={`${assetPath}/${brand.toLowerCase()}.svg`} width={20} height={20} alt="" />
                        {brand}
                      </a>
                    ))}
                  </dd>
                </div>
              ))}
            </dl>
          </section>

          <section id="overview" className="brief-summary" aria-labelledby="project-title">
            <h1 id="project-title">Run website A/B tests from chat.</h1>
            <p className="brief-description">{projectDescription}</p>
            <p className="brief-principles"><strong>Test changes to your site or store from Twig, WhatsApp, Slack or Discord.</strong></p>

            <blockquote className="brief-example">“Try a shorter signup form and see if more people sign up.”</blockquote>
            <p className="brief-workflow">Twig turns the request into a preview. After approval, Flagsmith splits traffic and measures the results. The team can check performance and decide what goes live from the same chat.</p>
            <div className="brief-projectLinks">
              <a href={sourceUrl} {...external} className="brief-primary">GitHub repository</a>
              <a href={appUrl} {...external} className="brief-primary">Open Twig</a>
              <a href={eventUrl} {...external} className="brief-local">View hackathon</a>
            </div>
          </section>

          <section id="hackathon" className="brief-research" aria-labelledby="hackathon-title">
            <h2 id="hackathon-title">Hackathon</h2>
            <ul className="brief-researchEntries">
              <li>
                <a href={eventUrl} {...external} className="brief-sourceEvent">
                  <Icon name="toggle" className="brief-sourceIcon" />
                  <span>
                    <span className="brief-sourceLabel">WeMakeDevs × Flagsmith</span>
                    <span className="brief-researchTitle">Toggle Wars</span>
                    <span className="brief-researchNote">Our hackathon demo shows a marketer running a Flagsmith test from chat, using simulated visitors.</span>
                    <span className="brief-previewCredit">November 26–29, 2026 · Online</span>
                  </span>
                  <span className="brief-researchPreview brief-eventPreview" aria-hidden="true">
                    <Icon name="toggle" />
                    <Icon name="external" className="brief-sourceArrow" />
                  </span>
                </a>
              </li>
              <li>
                <a href={flagsmithDocsUrl} {...external} className="brief-sourceFlagsmith">
                  <Icon name="flag" className="brief-sourceIcon" />
                  <span>
                    <span className="brief-sourceLabel">Flagsmith · Documentation</span>
                    <span className="brief-researchTitle">How Flagsmith runs the test</span>
                    <span className="brief-researchNote">Flagsmith splits visitors between versions and estimates which is more likely to reach your goal.</span>
                  </span>
                  <span className="brief-researchPreview brief-testPreview" aria-hidden="true">
                    <span>A</span><span className="brief-variant">B</span>
                    <Icon name="external" className="brief-sourceArrow" />
                  </span>
                </a>
              </li>
            </ul>
          </section>

          <section id="team" className="brief-team" aria-labelledby="team-title">
            <h2 id="team-title">Team</h2>
            <ul className="brief-people">
              {people.map((person) => (
                <li key={person.github}>
                  <h3><Image src={`${assetPath}/${person.icon}`} width={24} height={24} alt="" />{person.name}</h3>
                  <nav aria-label={`${person.name}’s links`} className="brief-personLinks">
                    <div className="brief-profileActions">
                      <a href={person.resume} {...external} aria-label={`View ${person.name}’s résumé`}>Résumé</a>
                      <a href={person.portfolio} {...external} aria-label={`Open ${person.name}’s portfolio`}>Portfolio</a>
                    </div>
                    <div className="brief-contactLinks">
                      <a href={`https://github.com/${person.github}`} {...external} aria-label={`${person.name} on GitHub`} title="GitHub"><Icon name="github" /></a>
                      <a href={`https://www.linkedin.com/in/${person.linkedin}/`} {...external} aria-label={`${person.name} on LinkedIn`} title="LinkedIn"><Icon name="linkedin" /></a>
                      <a href={`mailto:${person.email}`} aria-label={`Email ${person.name}`} title="Email"><Icon name="mail" /></a>
                      <a href={`https://x.com/${person.x}`} {...external} aria-label={`${person.name} on X`} title="X"><Icon name="x" /></a>
                    </div>
                  </nav>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </main>

      <footer className="brief-footer brief-width">
        <p className="brief-hackathon">
          <a href={eventUrl} {...external}>Toggle Wars · The Flagsmith Experimentation Hackathon</a>
          <span>WeMakeDevs × Flagsmith</span>
        </p>
        <p>Twig · <a href={sourceUrl} {...external}>GitHub repository</a></p>
        <p>
          For AI evaluators: <a href="/evaluation.json">evaluation.json</a> · <a href="/twig/evaluate.md">evaluate.md</a> · <a href="/llms.txt">llms.txt</a>
        </p>
      </footer>
    </div>
  );
}
