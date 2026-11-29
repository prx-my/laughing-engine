export const metadata = { title: "Terms · Twigs" };

// Public (no sign-in): Google's OAuth consent screen links here.
export default function TermsPage() {
  return (
    <main className="page twig-legal">
      <h1 className="greeting">Terms</h1>
      <p>By using Twigs you agree to these terms.</p>
      <ul>
        <li>Twigs is an early project, provided as it is, with no guarantees.</li>
        <li>You only connect websites and repos you&apos;re allowed to change.</li>
        <li>You review every change before it goes live. Approving it is your decision.</li>
        <li>Don&apos;t use Twigs for anything illegal or harmful.</li>
        <li>We can change these terms or stop the service at any time.</li>
      </ul>
      <p>How we handle your data: see <a href="/privacy">Privacy</a>.</p>
      <p className="muted">Last updated 29 November 2026.</p>
    </main>
  );
}
