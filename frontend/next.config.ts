import type { NextConfig } from "next";

const backendTarget = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  images: {
    unoptimized: true,
  },
  async rewrites() {
    if (process.env.NEXT_PUBLIC_API_URL) {
      return [];
    }
    return [
      { source: "/api/:path*", destination: `${backendTarget}/api/:path*` },
      { source: "/media/:path*", destination: `${backendTarget}/media/:path*` },
      { source: "/assets/:path*", destination: `${backendTarget}/assets/:path*` },
    ];
  },
};

export default nextConfig;
