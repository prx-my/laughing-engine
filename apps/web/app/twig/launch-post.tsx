"use client";

import Script from "next/script";

type Twttr = { widgets?: { load: () => void } };

// The launch post on X, embedded with X's own widget so its likes, reposts and replies are live.
// Until the widget loads (or if it is blocked) it is a plain link to the post.
export default function LaunchPost({ url }: { url: string }) {
  return (
    <>
      <blockquote className="twitter-tweet" data-dnt="true" data-theme="light" data-conversation="none">
        <a href={url}>Twig&rsquo;s launch post on X</a>
      </blockquote>
      <Script
        src="https://platform.twitter.com/widgets.js"
        strategy="lazyOnload"
        onReady={() => (window as unknown as { twttr?: Twttr }).twttr?.widgets?.load()}
      />
    </>
  );
}
