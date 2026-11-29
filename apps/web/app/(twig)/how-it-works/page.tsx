import { publicMetadata } from "@/lib/seo";
import TwigTitle from "../../twig-title";

export const metadata = publicMetadata(
  "/how-it-works",
  "How Twig works | From a chat message to an A/B test",
  "See how Twig turns a chat request into a website preview, runs an A/B test with Flagsmith after approval, and brings the results back to the conversation.",
);

export default function HowItWorks() {
  return (
    <main className="twig-workflow" aria-labelledby="twig-workflow-title">
      <TwigTitle id="twig-workflow-title" className="twig-workflow-title" text="How it works" tone="ink" />
      <ol className="twig-steps">
        <li className="twig-arrive">
          <h2>Describe the change.</h2>
          <p>Tell Twig what you want to try on your site.</p>
        </li>
        <li className="twig-arrive">
          <h2>Approve a preview.</h2>
          <p>Review the variant and choose what you’ll measure before the test goes live.</p>
        </li>
        <li className="twig-arrive">
          <h2>See what works.</h2>
          <p>Compare the results, then decide whether to roll out the change.</p>
        </li>
      </ol>
    </main>
  );
}
