import type { Metadata } from "next";
import { Geist, Geist_Mono, Newsreader } from "next/font/google";
import { siteUrl } from "@/lib/seo";
import { socialMetadata } from "@/lib/social-metadata";
import TwigFavicon from "./twig-favicon";
import VisitStats from "./visit-stats";
import "./globals.css";
import "./chat.css";

const sans = Geist({ subsets: ["latin"], variable: "--font-sans" });
const mono = Geist_Mono({ subsets: ["latin"], variable: "--font-mono" });
const serif = Newsreader({ subsets: ["latin"], variable: "--font-serif", style: ["normal", "italic"] });

const description = "Ask for a change, approve the preview, and let Flagsmith pick the winner.";

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: "Twig",
  description,
  applicationName: "Twig",
  authors: [{ name: "The Twig team", url: `${siteUrl}/twig#team` }],
  category: "technology",
  robots: { index: false, follow: false },
  ...socialMetadata("Twig", description),
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable} ${serif.variable}`}>
      <head>
        <link id="twig-favicon" rel="icon" href="/favicon.ico?v=2" />
      </head>
      <body>
        <TwigFavicon />
        {children}
        <VisitStats />
      </body>
    </html>
  );
}
