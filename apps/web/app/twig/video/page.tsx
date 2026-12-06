import Link from "next/link";
import JsonLd from "@/components/json-ld";
import { demo } from "@/lib/demo";
import { demoPath, projectPath, publicMetadata, twigApp, writeupUrl } from "@/lib/seo";
import Transcript, { transcriptText } from "@/components/transcript";
import { transcriptMarkdown } from "@/lib/demo-transcript";
import DemoVideo from "../demo-video";
import "../page.css";
import "./transcript.css";

export const metadata = publicMetadata(demoPath, "Twig demo | A/B testing from chat with Flagsmith", demo.description, undefined,
  ["Twig demo", "A/B testing demo video", "Flagsmith experiment demo"]);

const videoSeconds = 101; // demo.duration, PT1M41S

const chapters = [
  { time: "0:00", seconds: 0, title: "Test a website by sending a message" },
  { time: "0:14", seconds: 14, title: "Ask from web chat, WhatsApp, Slack, or Discord" },
  { time: "0:29", seconds: 29, title: "Turn a request into a change you can preview" },
  { time: "0:50", seconds: 50, title: "Approve the preview and split traffic with Flagsmith" },
  { time: "1:06", seconds: 66, title: "Review the experiment and decide whether to wait" },
  { time: "1:17", seconds: 77, title: "Approve the rollout for everyone" },
];

export default function TwigVideo() {
  return (
    <main className="brief-watch">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "@id": `${demo.url}#video`,
        name: demo.name,
        description: demo.description,
        thumbnailUrl: demo.thumbnailUrl,
        uploadDate: demo.uploadDate,
        duration: demo.duration,
        embedUrl: demo.embedUrl,
        mainEntityOfPage: demo.url,
        sameAs: demo.youtubeUrl,
        about: { "@id": twigApp["@id"] },
        transcript: transcriptText(transcriptMarkdown),
        // the chapters as key moments in search results
        hasPart: chapters.map(({ seconds, title }, i) => ({
          "@type": "Clip",
          name: title,
          startOffset: seconds,
          endOffset: chapters[i + 1]?.seconds ?? videoSeconds,
          url: `${demo.youtubeUrl}&t=${seconds}s`,
        })),
      }} />
      <div className="brief-videoPage">
        <nav aria-label="Video navigation">
          <Link href={`${projectPath}#demo`}>← Back to Twig</Link>
        </nav>
        <DemoVideo />
      </div>
      <section className="brief-videoSummary" aria-labelledby="video-title">
        <h1 id="video-title">Twig demo: A/B testing from chat</h1>
        <p>{demo.description} The hackathon signup test used simulated visitors.</p>
        <ol aria-label="Video chapters">
          {chapters.map(({ time, seconds, title }) => (
            <li key={seconds}><a href={`${demo.youtubeUrl}&t=${seconds}s`}>{time} {title}</a></li>
          ))}
        </ol>
        <p><a href={demo.youtubeUrl}>Watch on YouTube</a> · <a href="#transcript">Read the transcript</a> · <a href="https://x.com/_prxmy/status/2127296671000485979">Launch post on X</a> · <a href={writeupUrl}>Read the technical write-up on DEV</a></p>
      </section>
      <details className="brief-transcriptBlock" id="transcript" open>
        <summary>Transcript</summary>
        <p>
          Everything on screen, scene by scene, and the two voice-over lines. Also available as <a href="/twig/video/transcript.md">Markdown</a>.
        </p>
        <Transcript markdown={transcriptMarkdown} />
      </details>
    </main>
  );
}
