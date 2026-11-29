import type { Metadata } from "next";
import { Rail } from "@/components/rail";
import { ResultsDashboard } from "@/components/results-dashboard";

export const metadata: Metadata = { title: "Results · Twig" };

// Depends on who is signed in, so it renders per request.
export const instant = false;

/** A project's test results: /p/<project>/results. */
export default async function ResultsPage({ params }: PageProps<"/p/[slug]/results">) {
  const { slug } = await params;
  return (
    <div className="app twig-workspace">
      <Rail project={slug} results />
      <ResultsDashboard project={slug} />
    </div>
  );
}
