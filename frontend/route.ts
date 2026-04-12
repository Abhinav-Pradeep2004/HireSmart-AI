/*
 * app/api/auth/[...nextauth]/route.ts
 *
 * WHY [...nextauth]?
 * The [...nextauth] is a "catch-all" route segment in Next.js.
 * NextAuth needs multiple endpoints: /api/auth/signin, /api/auth/callback/google,
 * /api/auth/session, /api/auth/signout, etc.
 * The catch-all handles ALL of them from this one file.
 *
 * NextAuth manages:
 *  - Session creation and validation
 *  - JWT signing and reading
 *  - OAuth dance with Google
 *  - CSRF protection on sign-in forms
 */

import NextAuth from "next-auth";
import type { NextAuthOptions } from "next-auth";
import GoogleProvider from "next-auth/providers/google";
import CredentialsProvider from "next-auth/providers/credentials";

export const authOptions: NextAuthOptions = {
  providers: [
    /*
     * Google OAuth — for candidates only.
     * Users click "Sign in with Google", Google redirects back here,
     * NextAuth creates a session. Fast, no password to remember.
     *
     * Setup: Google Cloud Console → OAuth 2.0 Client → add
     * http://localhost:3000/api/auth/callback/google as redirect URI.
     */
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID!,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
    }),

    /*
     * Credentials — for admin users (email + password).
     * Admins are invite-only and don't use Google OAuth.
     * We call our FastAPI backend to validate the password.
     */
    CredentialsProvider({
      name: "credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.email || !credentials?.password) return null;

        try {
          /*
           * We delegate authentication to FastAPI.
           * FastAPI checks the password hash in Supabase and returns
           * the user object with their role if valid.
           */
          const res = await fetch(
            `${process.env.BACKEND_URL}/api/auth/login`,
            {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                email: credentials.email,
                password: credentials.password,
              }),
            }
          );

          if (!res.ok) return null;

          const user = await res.json();
          return user;
        } catch {
          return null;
        }
      },
    }),
  ],

  callbacks: {
    /*
     * jwt callback — runs when a JWT is created or updated.
     * We attach the user's role and id to the token here.
     * This is what middleware reads to enforce RBAC — no DB call needed.
     *
     * `user` is only present on the FIRST sign-in.
     * After that, the token persists from the previous call.
     */
    async jwt({ token, user, account }) {
      if (user) {
        token.role = (user as any).role ?? "candidate";
        token.userId = user.id;
      }

      /*
       * Google OAuth users are always candidates.
       * The role is set during the signIn callback below.
       */
      if (account?.provider === "google" && !token.role) {
        token.role = "candidate";
      }

      return token;
    },

    /*
     * session callback — runs when useSession() or getServerSession() is called.
     * We expose role and userId to the client so UI can show/hide admin elements.
     */
    async session({ session, token }) {
      if (token) {
        session.user.role = token.role as string;
        session.user.id = token.userId as string;
      }
      return session;
    },

    /*
     * signIn callback — runs just before a session is created.
     * For Google sign-ins, we register the user in our backend if first time.
     * We also ensure Google users are marked as "candidate" in our DB.
     */
    async signIn({ user, account }) {
      if (account?.provider === "google") {
        try {
          await fetch(`${process.env.BACKEND_URL}/api/auth/google-signin`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              email: user.email,
              name: user.name,
              google_id: account.providerAccountId,
            }),
          });
        } catch {
          return false; // Reject sign-in if backend is down
        }
      }
      return true;
    },
  },

  pages: {
    /*
     * Custom pages — we build these ourselves instead of using NextAuth defaults.
     * /login is our branded sign-in page.
     */
    signIn: "/login",
    error: "/login",
  },

  session: {
    /*
     * strategy: "jwt" means sessions are stored in a signed JWT cookie.
     * No database session table needed. Faster and simpler.
     * The token is validated on every request by NextAuth.
     */
    strategy: "jwt",
    maxAge: 7 * 24 * 60 * 60, // 7 days
  },

  secret: process.env.NEXTAUTH_SECRET,
};

const handler = NextAuth(authOptions);

/*
 * Next.js App Router needs named exports for HTTP methods.
 * NextAuth handles GET (session reads) and POST (sign-in, sign-out).
 */
export { handler as GET, handler as POST };