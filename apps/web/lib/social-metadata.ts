import type { Metadata } from "next";

export function socialPreviewImage(name: string, alt: string) {
  return { url: `/brand/twig-${name}-preview.jpg`, width: 1200, height: 630, alt };
}

const defaultImage = socialPreviewImage("social", "Twig. Run website A/B tests from chat.");

export function socialMetadata(
  title: string,
  description: string,
  url?: string,
  image = defaultImage,
): Pick<Metadata, "openGraph" | "twitter"> {
  return {
    openGraph: { type: "website", siteName: "Twig", title, description, url, images: [image] },
    twitter: { card: "summary_large_image", title, description, images: [image] },
  };
}
