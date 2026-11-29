import type { Metadata } from "next";
import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { ChatDashboard } from "@/components/chat-dashboard";
import { Rail } from "@/components/rail";
import { VisitorRail } from "@/components/share";
import { fetchFlagsmithUrl, fetchProject } from "@/lib/server";

export const metadata: Metadata = { title: "Live test · Twig" };

// Reads the URL and who is looking, so it renders per request.
export const instant = false;

/** One chat's test: /home/<project>/<chat>/dashboard opens it on Flagsmith's own dashboard (read-only, anyone
 *  with the link). Before the chat has a test, it says so here. */
export default async function DashboardPage({ params }: PageProps<"/home/[slug]/[chat]/dashboard">) {
  const { slug, chat } = await params;
  const id = /-?([0-9a-f]{8})$/.exec(chat)?.[1];
  if (!id) notFound();
  const cookie = (await cookies()).toString();
  const flagsmith = await fetchFlagsmithUrl(id, cookie);
  if (flagsmith) redirect(flagsmith);
  const project = await fetchProject(slug, cookie);
  if (!project) notFound();
  return (
    <div className="app twig-workspace">
      {project.signed_in ? <Rail project={slug} chat={id} /> : <VisitorRail project={project} chat={id} />}
      <ChatDashboard key={id} chatId={id} project={slug} chatSlug={chat} />
    </div>
  );
}
