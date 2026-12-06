import { demo } from "@/lib/demo";

export default function DemoVideo({ autoplay = false }: { autoplay?: boolean }) {
  return (
    <iframe
      className="brief-embed"
      src={autoplay ? `${demo.embedUrl}?autoplay=1` : demo.embedUrl}
      title="Twig project demo video"
      allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
      referrerPolicy="strict-origin-when-cross-origin"
      allowFullScreen
    />
  );
}
