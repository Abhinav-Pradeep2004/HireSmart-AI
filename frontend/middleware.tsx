/*
 * middleware.ts — Next.js Edge Middleware
 *
 * WHY middleware?
 * This file runs on Vercel's Edge Network BEFORE any page renders.
 * It intercepts every request and checks if the user is allowed to be there.
 *
 * This is our first line of RBAC (Role-Based Access Control) defence:
 *  - /admin/* routes → only users with role "admin" or "super_admin"
 *  - /app/* routes   → only authenticated users with role "candidate"
 *  - Unauthenticated users → redirect to /login
 *
 * Because this runs at the edge (before the server), it's extremely fast.
 * No database call needed — we read the role directly from the JWT token.
 */

import { withAuth } from "next-auth/middleware";
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export default withAuth(
  function middleware(req: NextRequest) {
    const token = (req as any).nextauth?.token;
    const { pathname } = req.nextUrl;

    /*
     * If someone tries to access /admin/* routes:
     * Check if their JWT role is admin or super_admin.
     * If not → redirect them to the candidate portal.
     * This prevents candidates from ever seeing admin pages.
     */
    if (pathname.startsWith("/admin")) {
      if (token?.role !== "admin" && token?.role !== "super_admin") {
        return NextResponse.redirect(new URL("/app/jobs", req.url));
      }
    }

    /*
     * If someone tries to access /app/* routes:
     * Check if their JWT role is candidate.
     * Admins shouldn't use the candidate portal either.
     */
    if (pathname.startsWith("/app")) {
      if (token?.role !== "candidate") {
        return NextResponse.redirect(new URL("/admin/dashboard", req.url));
      }
    }

    return NextResponse.next();
  },
  {
    callbacks: {
      /*
       * authorized: returning false triggers withAuth to redirect to /login.
       * We return true if ANY valid token exists — the role checks above
       * handle finer-grained access.
       */
      authorized: ({ token }) => !!token,
    },
  }
);

/*
 * config.matcher tells Next.js WHICH routes this middleware runs on.
 * We match /admin/* and /app/* — everything else (login, public pages, API)
 * is unprotected and bypasses middleware entirely.
 *
 * The negative lookahead (?!api|_next|.*\\..*) excludes:
 *   - /api/* routes (handled by NextAuth itself)
 *   - /_next/* (static assets)
 *   - Files with extensions like .ico, .png (public assets)
 */
export const config = {
  matcher: ["/admin/:path*", "/app/:path*"],
};