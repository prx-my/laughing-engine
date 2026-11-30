import { NextResponse, type NextRequest } from "next/server";
import { indexNowKeyPath } from "./lib/seo";

// The API still verifies the session signature on authenticated requests.
const publicPages = new Set([
  "/", "/home", "/how-it-works", "/login", "/twig", "/twig/video",
  "/robots.txt", "/sitemap.xml", "/llms.txt", "/twig/opengraph-image", indexNowKeyPath,
  "/twig-cormorant.woff2",
  "/twig-title-grain.png",
  "/twig-feather.png",
  "/twig-wordmark.png",
  "/twig-wordmark.svg",
  "/twig-icon-dark.svg",
  "/twig-icon-light.svg",
]);

export function proxy(request: NextRequest) {
  const signedIn = request.cookies.has("le_session");
  const pathname = request.nextUrl.pathname;

  // /home/<project>, its chats and its results are shareable links: anyone can read them, signed in or not
  const shared = pathname.startsWith("/home/");
  if (!signedIn && !shared && !publicPages.has(pathname)) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (signedIn && pathname === "/login") {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  // privacy/terms: public, Google links them; brand/: provider logos; _t/: visit stats (next.config.ts);
  // the rest: Flagsmith's read-only dashboard
  matcher: ["/((?!auth/|api/|_next/|_t/|brand/|project/|organisation/|static/|config/|version|_backend_version|favicon.ico|privacy|terms).*)"],
};
