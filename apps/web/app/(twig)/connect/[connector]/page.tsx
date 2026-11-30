import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ConnectionDetail } from "@/components/connections";
import { connectorIds, connectors, isConnectorId } from "@/lib/connectors";

type Props = { params: Promise<{ connector: string }> };

export function generateStaticParams() {
  return connectorIds.map((connector) => ({ connector }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { connector } = await params;
  if (!isConnectorId(connector)) notFound();
  return {
    title: connectors[connector].name + " · Twig Connections",
    description: connectors[connector].summary,
  };
}

export default async function ConnectorPage({ params }: Props) {
  const { connector } = await params;
  if (!isConnectorId(connector)) notFound();
  return <ConnectionDetail connector={connector} />;
}
