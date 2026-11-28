import type { ReactNode } from "react";
import TwigShell from "../twig-shell";
import "../twig.css";

export default function TwigLayout({ children }: { children: ReactNode }) {
  return <TwigShell>{children}</TwigShell>;
}
