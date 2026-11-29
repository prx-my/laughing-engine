import { projectPath, publicMetadata } from "@/lib/seo";
import { TwigLink } from "../../twig-shell";
import TwigTitle from "../../twig-title";

export const metadata = publicMetadata(
  "/how-it-works",
  "How Twig works | From a chat message to an A/B test",
  "See how Twig turns a chat request into a website preview, runs an A/B test with Flagsmith after approval, and brings the results back to the conversation.",
);

export default function HowItWorks() {
  return (
    <main className="twig-workflow" aria-labelledby="twig-workflow-title">
      <TwigTitle id="twig-workflow-title" className="twig-workflow-title" text="How Twig works" tone="ink" />
      <ol className="twig-steps">
        <li className="twig-arrive">
          <h2>Describe the change.</h2>
          <p>Describe a change in Twig or WhatsApp, such as replacing a long signup form with a shorter one. Twig builds a version you can review.</p>
        </li>
        <li className="twig-arrive">
          <h2>Approve a preview.</h2>
          <p>Compare the preview with the current page and choose what counts as success. Once you approve it, Flagsmith splits traffic between the two versions and measures the outcome.</p>
        </li>
        <li className="twig-arrive">
          <h2>See what works.</h2>
          <p>Ask for results in the conversation. Use the evidence to decide whether to roll out the new version or stick with the original.</p>
          <p><TwigLink href={`${projectPath}#experiment`}>See the Toggle Wars experiment</TwigLink></p>
        </li>
      </ol>
    </main>
  );
}
