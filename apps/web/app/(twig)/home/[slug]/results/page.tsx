import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { Rail } from "@/components/rail";
import { ResultsDashboard } from "@/components/results-dashboard";
import { fetchProjects } from "@/lib/server";

export const metadata: Metadata = { title: "Results · Twig" };

// Depends on who is signed in, so it renders per request.
export const instant = false;

/** A project's test results: /home/<project>/results. */
export default async function ResultsPage({ params }: PageProps<"/home/[slug]/results">) {
  const { slug } = await params;
  const projects = await fetchProjects((await cookies()).toString());
  if (!projects) redirect("/auth/logout");
  const project = projects.find((p) => p.slug === slug);
  if (!project) notFound();
  return (
    <div className="app twig-workspace">
      <Rail project={slug} results />
      <ResultsDashboard key={slug} project={slug} title={project.title} />
    </div>
  );
}
