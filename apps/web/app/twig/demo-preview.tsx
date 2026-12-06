"use client";

import Image from "next/image";
import { useRef, useState } from "react";
import { demoPath } from "@/lib/seo";
import DemoVideo from "./demo-video";

export default function DemoPreview() {
  const [playing, setPlaying] = useState(false);
  const player = useRef<HTMLDivElement>(null);

  return (
    <div className="brief-video" ref={player} tabIndex={-1}>
      {playing ? <DemoVideo autoplay /> : (
        <a
          className="brief-videoPreview"
          href={demoPath}
          aria-label="Play the Twig demo video"
          onClick={(event) => {
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            player.current?.focus();
            setPlaying(true);
          }}
        >
          <Image
            src="/brand/twig-brief/demo-poster.webp"
            alt=""
            width={960}
            height={540}
            unoptimized
          />
          <span className="brief-videoPlay" aria-hidden="true" />
        </a>
      )}
    </div>
  );
}
