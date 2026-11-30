import type { ReactNode } from "react";
import { Suspense } from "react";
import { ConnectionNotice } from "@/components/connections";
import { GitHubNotice } from "@/components/github-notice";
import { Rail } from "@/components/rail";
import "./connections.css";

export default function ConnectLayout({ children }: { children: ReactNode }) {
  return (
    <div className="app twig-workspace connector-workspace">
      <Rail />
      <main className="main">
        <div className="scroll scroll-slim">
          <div className="connector-page">
            <Suspense>
              <GitHubNotice />
              <ConnectionNotice />
            </Suspense>
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}
