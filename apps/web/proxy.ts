import { NextResponse, type NextRequest } from "next/server";

// Cheap gate: no session cookie → /login. The API verifies the cookie's
// signature on every call, so this only decides which page to show.
export function proxy(request: NextRequest) {
  const signedIn = request.cookies.has("le_session");
  const onLogin = request.nextUrl.pathname === "/login";

  if (!signedIn && !onLogin) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (signedIn && onLogin) {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!auth/|api/|_next/|favicon.ico|privacy|terms).*)"], // privacy/terms: public, Google links them
};
