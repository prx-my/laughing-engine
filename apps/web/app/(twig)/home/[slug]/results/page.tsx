import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { Rail } from "@/components/rail";
import { ResultsDashboard } from "@/components/results-dashboard";
import { VisitorRail } from "@/components/share";
import { fetchProject } from "@/lib/server";

export const metadata: Metadata = { title: "Results · Twig" };

// Depends on who is looking, so it renders per request.
export const instant = false;

/** A project's test results: /home/<project>/results. Anyone with the link can see them. */
export default async function ResultsPage({ params }: PageProps<"/home/[slug]/results">) {
  const { slug } = await params;
  const project = await fetchProject(slug, (await cookies()).toString());
  if (!project) notFound();
  return (
    <div className="app twig-workspace">
      {project.signed_in ? <Rail project={slug} results /> : <VisitorRail project={project} results />}
      <ResultsDashboard key={slug} project={slug} title={project.title} />
    </div>
  );
}
