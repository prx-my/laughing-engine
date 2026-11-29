import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { NewChat } from "@/components/chat";
import { Rail } from "@/components/rail";
import { fetchProjects, fetchRailAccount } from "@/lib/server";
import { socialMetadata, socialPreviewImage } from "@/lib/social-metadata";
import { TwigBrand, TwigLink } from "../../twig-shell";

const title = "Home · Twig";
const description = "Sign in to open your projects and start an experiment.";

export const metadata: Metadata = {
  title,
  description,
  ...socialMetadata(title, description, "/home",
    socialPreviewImage("workspace-home", "Twig Home with a sign-in button.")),
};
export const instant = false;

export default async function TwigHome() {
  const session = await cookies();
  if (session.has("le_session")) {
    const cookie = session.toString();
    const [projects, account] = await Promise.all([fetchProjects(cookie), fetchRailAccount(cookie)]);
    if (!projects) redirect("/auth/logout");
    const project = projects[0];

    return (
      <div className="app twig-workspace twig-workspace-arrival">
        <Rail project={project?.slug} initialProjects={projects} initialAccount={account} />
        {project ? <NewChat project={project.slug} /> : (
          <main className="main">
            <div className="pagebar"><span className="muted">Home</span></div>
            <div className="page">
              <h1 className="greeting">Start with a project.</h1>
              <TwigLink href="/new" className="btn">New project</TwigLink>
            </div>
          </main>
        )}
      </div>
    );
  }

  return (
    <div className="twig-home-layout">
      <aside className="twig-home-sidebar" aria-label="Sidebar">
        <TwigBrand />
      </aside>
      <main className="twig-home-content" aria-labelledby="twig-home-title">
        <h1 id="twig-home-title" className="twig-arrive">Home</h1>
        <p className="twig-home-intro twig-arrive">{description}</p>
        <TwigLink href="/login" className="twig-workspace-entry twig-arrive">Sign in</TwigLink>
      </main>
    </div>
  );
}
