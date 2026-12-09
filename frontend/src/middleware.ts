import { NextResponse, type NextRequest } from "next/server";

/** UX guard only: the API is the security boundary. */
export function middleware(req: NextRequest) {
  if (req.cookies.has("access_token")) return NextResponse.next();
  const url = req.nextUrl.clone();
  const next = req.nextUrl.pathname + req.nextUrl.search;
  url.pathname = "/login";
  url.search = "";
  if (next && next !== "/") url.searchParams.set("next", next);
  return NextResponse.redirect(url);
}

export const config = {
  // Everything except the login page, the API proxy and static assets.
  matcher: ["/((?!login|api/|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)"],
};
