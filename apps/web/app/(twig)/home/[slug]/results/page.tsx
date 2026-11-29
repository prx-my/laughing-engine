import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { fetchProject } from "@/lib/server";

// Reads who is looking, so it renders per request.
export const instant = false;

/** Old results links: a project's tests now live on Flagsmith's own dashboard (read-only, anyone). */
export default async function ResultsPage({ params }: PageProps<"/home/[slug]/results">) {
  const { slug } = await params;
  const project = await fetchProject(slug, (await cookies()).toString());
  if (!project) notFound();
  redirect(project.flagsmith_url ?? `/home/${slug}`);
}
