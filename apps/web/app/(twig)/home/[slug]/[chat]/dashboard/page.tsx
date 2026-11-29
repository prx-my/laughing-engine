import { cookies } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { fetchFlagsmithUrl } from "@/lib/server";

// Reads the URL and who is looking, so it renders per request.
export const instant = false;

/** /home/<project>/<chat>/dashboard: this chat's test on Flagsmith's own dashboard (read-only, anyone with the
 *  link); before the chat has a test, the chat itself. */
export default async function DashboardPage({ params }: PageProps<"/home/[slug]/[chat]/dashboard">) {
  const { slug, chat } = await params;
  const id = /-?([0-9a-f]{8})$/.exec(chat)?.[1];
  if (!id) notFound();
  redirect((await fetchFlagsmithUrl(id, (await cookies()).toString())) ?? `/home/${slug}/${chat}`);
}
