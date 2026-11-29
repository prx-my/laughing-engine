import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { NewChat } from "@/components/chat";
import { Rail } from "@/components/rail";
import { SharedProject, VisitorRail } from "@/components/share";
import { fetchProject } from "@/lib/server";

// Depends on who is looking, so it renders per request.
export const instant = false;

/** A project: start a new change (its chats are in the sidebar). Anyone else with the link sees it read-only. */
export default async function ProjectPage({ params }: PageProps<"/home/[slug]">) {
  const { slug } = await params;
  const project = await fetchProject(slug, (await cookies()).toString());
  if (!project) notFound();

  return (
    <div className="app twig-workspace">
      {project.signed_in ? <Rail project={slug} /> : <VisitorRail project={project} />}
      {project.can_write ? <NewChat key={slug} project={slug} title={project.title} /> : <SharedProject project={project} />}
    </div>
  );
}
