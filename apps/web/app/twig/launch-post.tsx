"use client";

import Image from "next/image";
import Script from "next/script";
import { preconnect } from "react-dom";

type Twttr = { widgets?: { load: () => void } };

// The launch post on X, embedded with X's own widget so its likes, reposts and replies are live.
// X's script swaps the card below for the real post. Browsers that block X (Edge InPrivate,
// Brave shields, ad blockers) keep the card, so it is built to stand on its own.
export default function LaunchPost({ url }: { url: string }) {
  preconnect("https://platform.twitter.com");
  preconnect("https://cdn.syndication.twimg.com");
  return (
    <>
      <blockquote className="twitter-tweet brief-tweet" data-dnt="true" data-theme="light" data-conversation="none">
        <div className="brief-tweetHead">
          <span className="brief-tweetName">Prakhar Gupta</span>
          <span className="brief-tweetHandle">@_prxmy</span>
          <svg className="brief-tweetLogo" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M18.9 2H22l-6.8 7.8L23 22h-6.2l-4.9-6.4L6.3 22H3.2l7.3-8.3L1 2h6.3l4.4 5.9L18.9 2Zm-1.1 18.2h1.7L6.3 3.7H4.5l13.3 16.5Z" />
          </svg>
        </div>
        <p lang="en" dir="ltr">Introducing Twig<br /><br />A/B Test, with a Text. Use Twig</p>
        <a className="brief-tweetMedia" href={url} target="_blank" rel="noopener noreferrer" tabIndex={-1} aria-hidden="true">
          <Image src="/brand/twig-brief/demo-poster.webp" alt="" width={960} height={540} />
        </a>
        <div className="brief-tweetFoot">
          <time dateTime="2026-11-30">Nov 30, 2026</time>
          <a href={url} target="_blank" rel="noopener noreferrer">View on X</a>
        </div>
      </blockquote>
      <Script
        src="https://platform.twitter.com/widgets.js"
        strategy="afterInteractive"
        onReady={() => (window as unknown as { twttr?: Twttr }).twttr?.widgets?.load()}
      />
    </>
  );
}
