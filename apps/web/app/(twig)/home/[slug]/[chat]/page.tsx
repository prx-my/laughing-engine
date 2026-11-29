import { cookies } from "next/headers";
import { notFound } from "next/navigation";
import { Chat } from "@/components/chat";
import { Rail } from "@/components/rail";
import { VisitorRail } from "@/components/share";
import { fetchProjectWorkspace } from "@/lib/server";

// Reads the URL and who is looking, so it renders per request.
export const instant = false;

/** One change request: /home/<project>/<title-slug>-<id>. Only the id matters, so a renamed chat's old links still work.
 *  Anyone with the link can read it; only its owner can reply. */
export default async function ChatPage({ params }: PageProps<"/home/[slug]/[chat]">) {
  const { slug, chat } = await params;
  const id = /-?([0-9a-f]{8})$/.exec(chat)?.[1];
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
