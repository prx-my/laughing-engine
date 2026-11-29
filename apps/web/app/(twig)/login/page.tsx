import type { Metadata } from "next";
import { Suspense } from "react";
import { socialMetadata, socialPreviewImage } from "@/lib/social-metadata";
import { TwigBrand, TwigLink } from "../../twig-shell";
import TwigTitle from "../../twig-title";
import { LoginError } from "./login-error";

const title = "Sign in · Twig";
const description = "Sign in with Google to run website A/B tests from chat.";

export const metadata: Metadata = {
  title,
  description,
  ...socialMetadata(title, description, "/login",
    socialPreviewImage("login", "Twig sign-in page with the heading “Ship the winner” and a Continue with Google button.")),
};

export default function LoginPage() {
  return (
    <>
      <header className="twig-login-header twig-arrive">
        <TwigLink href="/" className="twig-home-link twig-login-back">
          <span aria-hidden="true">←</span> Back
        </TwigLink>
      </header>
      <main className="twig-login" aria-labelledby="twig-login-title">
        <div>
          <TwigTitle
            className="twig-login-title"
            id="twig-login-title"
            text={<>Ship the <em>winner</em>.</>}
            tone="ink"
          />
          <p className="twig-login-lede twig-arrive">
            Ask for a change in plain words. Approve the preview. Flagsmith picks the version that wins.
          </p>
          <div className="twig-login-actions">
            <a className="twig-login-action twig-arrive" href="/auth/google">
              <GoogleG />
              Continue with Google
            </a>
            <a
              className="twig-login-action twig-login-demo twig-arrive"
              href="https://twig.vertexfold.com/home/signup-demo/getting-started-with-the-signup-demo-f013d677"
            >
              Test for judge
            </a>
          </div>
          <Suspense>
            <LoginError />
          </Suspense>
        </div>
      </main>
      <footer className="twig-login-footer">
        <div className="twig-login-footer-links twig-arrive">
          <TwigBrand />
          <TwigLink href="/how-it-works" className="twig-text-link">How it works</TwigLink>
        </div>
      </footer>
    </>
  );
}

function GoogleG() {
  return (
    <svg aria-hidden width="18" height="18" viewBox="0 0 48 48">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}
