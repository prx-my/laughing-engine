export const metadata = { title: "Privacy · Twigs" };

// Public (no sign-in): Google's OAuth consent screen links here.
export default function PrivacyPage() {
  return (
    <main className="page twig-legal">
      <h1 className="greeting">Privacy</h1>
      <p>Twigs runs A/B tests on your website from a chat. This page says what it keeps and why.</p>
      <h2>What we keep</h2>
      <ul>
        <li>Your name and email from Google sign-in, to know who you are.</li>
        <li>Access to the GitHub repos you connect, stored encrypted, so the agent can make changes on a branch.</li>
        <li>Your WhatsApp number if you link it, so the bot knows it&apos;s you.</li>
        <li>Your chats with the agent and the screenshots it takes of your site.</li>
        <li>
          Visit statistics: which pages are opened, which buttons and links are clicked and where on the page, how fast pages load,
          and the browser, device, country and referring site. They are counted without cookies and without
          your name or email, and stay on our own server.
        </li>
      </ul>
      <h2>What we don&apos;t do</h2>
      <ul>
        <li>We don&apos;t sell or share your data, and we don&apos;t use it for ads.</li>
        <li>Nothing reaches your live site until you approve it.</li>
      </ul>
      <h2>Removing your data</h2>
      <p>Disconnect GitHub or WhatsApp any time from Connections. To delete everything, ask us and we&apos;ll remove it.</p>
      <p className="muted">Last updated 30 November 2026.</p>
    </main>
  );
}
