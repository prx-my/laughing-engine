import type { Metadata } from "next";
import Link from "next/link";
import DemoPlaceholder from "../demo-placeholder";
import "../page.css";

export const metadata: Metadata = {
  title: "Twig | Project demo",
};

export default function TwigVideo() {
  return (
    <main className="brief-videoPage">
      <nav aria-label="Video navigation">
        <Link href="/twig#demo">← Back to Twig</Link>
      </nav>
      <DemoPlaceholder />
    </main>
  );
}
