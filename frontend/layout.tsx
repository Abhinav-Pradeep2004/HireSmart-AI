/*
 * app/layout.tsx — Root layout
 *
 * This is the outermost layout wrapping EVERY page in the app.
 * In Next.js App Router, every route inherits from its closest layout.tsx.
 *
 * Responsibilities here:
 *  - Load the Inter font from Google Fonts (zero CLS, no flash)
 *  - Apply global CSS
 *  - Mount providers that every page needs (auth, query client)
 *  - Set default <html> and <body> attributes
 */

import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "@/styles/globals.css";
import { Providers } from "@/components/shared/Providers";

/*
 * next/font/google downloads and self-hosts the font at build time.
 * This means zero external font requests at runtime — faster and more private.
 * `subsets: ["latin"]` keeps the bundle small (we only need Latin characters).
 * `variable` lets us reference the font as a CSS variable: var(--font-inter)
 */
const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

/*
 * metadata is a Next.js 14 convention for <head> tags.
 * This sets the default title and description for the whole app.
 * Individual pages can override these with their own `export const metadata`.
 */
export const metadata: Metadata = {
  title: {
    default: "XYZ Tech Careers",
    template: "%s | XYZ Tech Careers",   // e.g. "Senior Engineer | XYZ Tech Careers"
  },
  description:
    "Find your role at XYZ Tech. Upload your resume, see your AI match score, and apply in minutes.",
  robots: {
    /*
     * We don't want this internal hiring tool indexed by Google.
     * Remove this if XYZ Tech wants public SEO.
     */
    index: false,
    follow: false,
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={inter.variable} suppressHydrationWarning>
      {/*
       * suppressHydrationWarning on <body> prevents React warnings
       * when browser extensions add attributes to <body> (e.g. Grammarly).
       */}
      <body className="min-h-screen bg-background font-sans antialiased" suppressHydrationWarning>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}