/** @type {import('next').NextConfig} */
const nextConfig = {
  /*
   * experimental.serverActions is on by default in Next.js 14.
   * We keep this file explicit so teammates know what's enabled.
   */

  images: {
    /*
     * Allow images from Supabase Storage.
     * Replace <your-project-ref> with your actual Supabase project ref.
     */
    remotePatterns: [
      {
        protocol: "https",
        hostname: "*.supabase.co",
        pathname: "/storage/v1/object/public/**",
      },
    ],
  },

  /*
   * Redirect the bare root "/" to the candidate portal.
   * Admins always navigate directly to /admin/dashboard.
   */
  async redirects() {
    return [
      {
        source: "/",
        destination: "/app/jobs",
        permanent: false,
      },
    ];
  },
};

module.exports = nextConfig;
