import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { ChatDashboard } from "@/components/chat-dashboard";
import { Rail } from "@/components/rail";
import { VisitorRail } from "@/components/share";
import { fetchProject } from "@/lib/server";

export const metadata: Metadata = { title: "Live test · Twig" };

// Reads the URL and who is looking, so it renders per request.
export const instant = false;

/** One chat's test, live from Flagsmith: /home/<project>/<chat>/dashboard. Anyone with the link can see it. */
export default async function DashboardPage({ params }: PageProps<"/home/[slug]/[chat]/dashboard">) {
  const { slug, chat } = await params;
  const id = /-?([0-9a-f]{8})$/.exec(chat)?.[1];
  if (!id) notFound();
  const project = await fetchProject(slug, (await cookies()).toString());
  if (!project) notFound();
  return (
    <div className="app twig-workspace">
      {project.signed_in ? <Rail project={slug} chat={id} /> : <VisitorRail project={project} chat={id} />}
      <ChatDashboard key={id} chatId={id} project={slug} chatSlug={chat} />
    </div>
  );
}
