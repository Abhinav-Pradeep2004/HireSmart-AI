/** @type {import('tailwindcss').Config} */
module.exports = {
  /*
   * darkMode: "class" means dark mode is toggled by adding the "dark" class
   * to the <html> element — not by OS preference automatically.
   * This gives us full control.
   */
  darkMode: ["class"],

  /*
   * content tells Tailwind WHERE to look for class names.
   * It scans these files and only includes CSS for classes it finds.
   * This keeps your final CSS bundle tiny.
   */
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],

  theme: {
    extend: {
      /*
       * We use CSS custom properties for colors so they swap automatically
       * between light and dark mode. Tailwind reads these from our globals.css.
       * This is the shadcn/ui pattern.
       */
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",

        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },

        /*
         * Custom semantic tokens for our ATS score system.
         * Used as: text-ats-good, bg-ats-mid, etc.
         */
        ats: {
          good: "#1D9E75",
          mid: "#EF9F27",
          poor: "#D85A30",
        },

        /*
         * Portal-specific brand colors.
         * Admin portal uses violet, candidate uses teal.
         */
        violet: {
          50: "#EEEDFE",
          100: "#CECBF6",
          400: "#7F77DD",
          600: "#534AB7",
          800: "#3C3489",
          900: "#26215C",
        },
        teal: {
          50: "#E1F5EE",
          100: "#9FE1CB",
          400: "#1D9E75",
          600: "#0F6E56",
          800: "#085041",
          900: "#04342C",
        },
      },

      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },

      fontFamily: {
        sans: ["Inter", "var(--font-inter)", "system-ui", "sans-serif"],
      },
    },
  },

  plugins: [
    /*
     * tailwindcss-animate: adds animation utilities like animate-in, fade-in,
     * slide-in-from-bottom etc. Required by many shadcn/ui components.
     */
    require("tailwindcss-animate"),
  ],
};
