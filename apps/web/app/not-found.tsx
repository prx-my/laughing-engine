import LostBranch from "./lost-branch";
import TwigShell, { TwigLink } from "./twig-shell";
import "./twig.css";

export const metadata = { title: "Page not found · Twig" };

// Unknown URLs, and notFound() from any page (a project or chat that doesn't exist).
export default function NotFound() {
  return (
    <TwigShell>
      <LostBranch eyebrow="404 · Page not found" title="This branch didn’t grow.">
        <p>The page you followed isn’t here. It may have moved, or the link was cut short.</p>
        <div className="twig-login-actions">
          <TwigLink href="/" className="twig-login-action">Back to Twig</TwigLink>
          <TwigLink href="/how-it-works" className="twig-login-action twig-login-demo">How it works</TwigLink>
        </div>
      </LostBranch>
    </TwigShell>
  );
}
