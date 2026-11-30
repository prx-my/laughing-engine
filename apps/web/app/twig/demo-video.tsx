import { demo } from "@/lib/demo";

export default function DemoVideo() {
  return (
    <iframe
      className="brief-embed"
      src={demo.embedUrl}
      title="Twig project demo video"
      allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
      referrerPolicy="strict-origin-when-cross-origin"
      allowFullScreen
    />
  );
}
