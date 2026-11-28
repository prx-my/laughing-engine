import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { Chat } from "@/components/chat";
import { Rail } from "@/components/rail";
import { fetchProjects } from "@/lib/server";

// Depends on who is signed in, so it renders per request.
export const instant = false;

export default async function ProjectPage({ params }: PageProps<"/p/[slug]">) {
  const { slug } = await params;
  const projects = await fetchProjects((await cookies()).toString());
  if (!projects) redirect("/auth/logout");
  const project = projects.find((p) => p.slug === slug);
  if (!project) notFound();

  return (
    <div className="app">
      <Rail current={slug} />
      {/* key: a fresh chat (and event stream) per project */}
      <Chat key={slug} slug={slug} title={project.title} />
    </div>
  );
}
