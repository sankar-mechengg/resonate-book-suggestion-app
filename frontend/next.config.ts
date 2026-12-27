import type { NextConfig } from "next";

// The browser only ever talks to this site. /api is passed on to the backend,
// so login cookies are first-party and no CORS setup is needed.
const backend = process.env.BACKEND_URL?.trim().replace(/\/+$/, "");

if (process.env.VERCEL && !backend) {
  throw new Error(
    "BACKEND_URL is not set. Add your Railway URL (https://....up.railway.app) in " +
      "Vercel > Settings > Environment Variables, then redeploy.",
  );
}

const nextConfig: NextConfig = {
  poweredByHeader: false,
  experimental: { proxyTimeout: 120_000 },
  turbopack: {
    root: import.meta.dirname,
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backend || "http://127.0.0.1:8000"}/api/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
