import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { Chat } from "@/components/chat";
import { Rail } from "@/components/rail";
import { VisitorRail } from "@/components/share";
import { fetchProject, fetchProjectWorkspace } from "@/lib/server";
import { socialMetadata } from "@/lib/social-metadata";

// Reads the URL and who is looking, so it renders per request.
export const instant = false;

function chatId(chat: string) {
  return /-?([0-9a-f]{8})$/.exec(chat)?.[1];
}

export async function generateMetadata({ params }: PageProps<"/home/[slug]/[chat]">) {
  const { slug, chat } = await params;
  const id = chatId(chat);
  if (!id) return {};

  const project = await fetchProject(slug, "").catch(() => null);
  const change = project?.chats.find((entry) => entry.id === id);
  if (!project || !change) return {};

  return socialMetadata(
    `${change.title} · Twig`,
    `View this shared change, its previews, and test results in ${project.title}.`,
    `/home/${encodeURIComponent(project.slug)}/${encodeURIComponent(change.slug)}`,
  );
}

/** One change request: /home/<project>/<title-slug>-<id>. Only the id matters, so a renamed chat's old links still work.
 *  Anyone with the link can read it; only its owner can reply. */
export default async function ChatPage({ params }: PageProps<"/home/[slug]/[chat]">) {
  const { slug, chat } = await params;
  const id = chatId(chat);
  if (!id) notFound();
  const session = await cookies();
  const { project, initialProjects, initialAccount } = await fetchProjectWorkspace(slug, session.toString(), session.has("le_session"));
  if (!project) notFound();

  return (
    <div className="app twig-workspace twig-open-chat">
      {project.signed_in
        ? <Rail project={slug} chat={id} initialProjects={initialProjects} initialAccount={initialAccount} />
        : <VisitorRail project={project} chat={id} />}
      <Chat key={id} chatId={id} project={slug} />
    </div>
  );
}
