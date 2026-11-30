"use client";

import { useEffect } from "react";
import LostBranch from "./lost-branch";
import TwigShell, { TwigLink } from "./twig-shell";
import "./twig.css";

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <TwigShell>
      <ErrorContent retry={retry} />
    </TwigShell>
  );
}

export function ErrorContent({ retry }: { retry: () => void }) {
  return (
    <LostBranch eyebrow="Something went wrong" title="This branch snapped." lost="error">
      <p>Something broke on our side, not yours. Try again, or head back to Twig.</p>
      <div className="twig-login-actions">
        <button type="button" onClick={() => retry()} className="twig-login-action">Try again</button>
        <TwigLink href="/" className="twig-login-action twig-login-demo">Back to Twig</TwigLink>
      </div>
    </LostBranch>
  );
}
