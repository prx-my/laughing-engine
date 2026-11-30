import type { Metadata } from "next";
import { Connections } from "@/components/connections";
import { socialMetadata, socialPreviewImage } from "@/lib/social-metadata";

const title = "Connections · Twig";
const description = "Connect your website, code, and messaging apps to Twig.";

export const metadata: Metadata = {
  title,
  description,
  ...socialMetadata(title, description, "/connect",
    socialPreviewImage("connections", "Twig Connections showing available integrations.")),
};

export default function ConnectPage() {
  return <Connections />;
}
