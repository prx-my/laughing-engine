import JsonLd from "@/components/json-ld";
import { publicMetadata, siteUrl, twigApp } from "@/lib/seo";
import TwigTitle from "../../twig-title";

const description = "See how Twig turns a chat request into a website preview, runs an A/B test with Flagsmith after approval, and brings the results back to the conversation.";

export const metadata = publicMetadata(
  "/how-it-works",
  "How Twig works | From a chat message to an A/B test",
  description,
  undefined,
  ["how to run an A/B test", "A/B test from a chat message", "approve a website change before it goes live"],
);

// shown on the page and described in the HowTo markup, so the two can't drift apart
const steps = [
  { name: "Describe the change.", text: "Tell Twig what you want to try on your site." },
  { name: "Approve a preview.", text: "Review the variant and choose what you’ll measure before the test goes live." },
  { name: "See what works.", text: "Compare the results, then decide whether to roll out the change." },
];

export default function HowItWorks() {
  return (
    <main className="twig-workflow" aria-labelledby="twig-workflow-title">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "HowTo",
        "@id": `${siteUrl}/how-it-works#howto`,
        name: "How to run a website A/B test from chat with Twig",
        description,
        about: { "@id": twigApp["@id"] },
        step: steps.map((step, i) => ({ "@type": "HowToStep", position: i + 1, name: step.name, text: step.text })),
      }} />
      <TwigTitle id="twig-workflow-title" className="twig-workflow-title" text="How it works" tone="ink" />
      <ol className="twig-steps">
        {steps.map((step) => (
          <li key={step.name} className="twig-arrive">
            <h2>{step.name}</h2>
            <p>{step.text}</p>
          </li>
        ))}
      </ol>
    </main>
  );
}
