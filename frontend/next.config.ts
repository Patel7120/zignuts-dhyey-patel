import type { NextConfig } from "next";

// Build-time values (Docker build args). Rewrites are baked into the standalone build.
const apiInternalUrl = process.env.API_INTERNAL_URL ?? "http://api:8000";
const appTimezone = process.env.APP_TIMEZONE ?? "UTC";

const nextConfig: NextConfig = {
  output: "standalone",
  env: {
    NEXT_PUBLIC_APP_TIMEZONE: appTimezone,
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiInternalUrl}/:path*` }];
  },
};

export default nextConfig;
