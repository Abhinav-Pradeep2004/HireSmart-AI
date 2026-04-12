/*
 * components/shared/Providers.tsx
 *
 * WHY a separate Providers component?
 * Next.js App Router layouts are Server Components by default.
 * But React Context (used by NextAuth, TanStack Query, etc.) only works
 * in Client Components. So we isolate all providers here and mark this
 * file "use client" — keeping the layout itself a Server Component.
 *
 * This is the standard Next.js 14 pattern.
 */

"use client";

import { SessionProvider } from "next-auth/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { useState } from "react";
import { Toaster } from "@/components/ui/toaster";

export function Providers({ children }: { children: React.ReactNode }) {
  /*
   * useState ensures each user gets their OWN QueryClient instance.
   * If we wrote `const queryClient = new QueryClient()` at module level,
   * all users on the server would SHARE one cache — a serious data leak.
   */
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            /*
             * staleTime: 30s — data is considered fresh for 30 seconds.
             * TanStack Query won't refetch in the background during this window.
             * Good for job listings (they don't change every second).
             */
            staleTime: 30 * 1000,

            /*
             * retry: 1 — if a request fails, try once more before showing error.
             * Default is 3 which feels too slow for a hiring app.
             */
            retry: 1,
          },
        },
      })
  );

  return (
    /*
     * SessionProvider (NextAuth) — makes useSession() available everywhere.
     * Must wrap the entire app.
     */
    <SessionProvider>
      {/*
       * QueryClientProvider — makes useQuery(), useMutation() available.
       * client={queryClient} passes our configured instance.
       */}
      <QueryClientProvider client={queryClient}>
        {children}

        {/*
         * Toaster renders toast notifications anywhere in the app.
         * Usage: import { toast } from "@/components/ui/use-toast"
         *        toast({ title: "Applied!", description: "Good luck." })
         */}
        <Toaster />

        {/*
         * ReactQueryDevtools — only renders in development.
         * Shows a floating panel to inspect cache, queries, mutations.
         * Invaluable for debugging. Automatically excluded from production builds.
         */}
        <ReactQueryDevtools initialIsOpen={false} />
      </QueryClientProvider>
    </SessionProvider>
  );
}