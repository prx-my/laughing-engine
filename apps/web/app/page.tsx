import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { fetchProjects } from "@/lib/server";

// Depends on who is signed in, so it renders per request.
export const instant = false;

// Home: straight into the first project's chat.
export default async function Home() {
  const projects = await fetchProjects((await cookies()).toString());
  if (!projects) redirect("/auth/logout");
  if (!projects.length) redirect("/login?error=noproject");
  redirect(`/p/${projects[0].slug}`);
}
