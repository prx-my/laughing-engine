import { NextResponse, type NextRequest } from "next/server";

// Pages that need a session. Everything else is public (the landing, /home/<project> share links,
// legal pages, assets) or a 404, which should show as one, not as a sign-in.
// The API still verifies the session signature on authenticated requests.
const privatePages = ["/new", "/connect"];

export function proxy(request: NextRequest) {
  const signedIn = request.cookies.has("le_session");
  const pathname = request.nextUrl.pathname;

  if (!signedIn && privatePages.some((page) => pathname === page || pathname.startsWith(`${page}/`))) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (signedIn && pathname === "/login") {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  // auth/, api/: FastAPI; _t/: visit stats (next.config.ts); the rest: Flagsmith's read-only dashboard
  matcher: ["/((?!auth/|api/|_next/|_t/|brand/|project/|organisation/|static/|config/|version|_backend_version|favicon.ico).*)"],
};
