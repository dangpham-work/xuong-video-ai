import path from "node:path";

import type { NextConfig } from "next";

// Web app chỉ gọi API; mọi luật nghiệp vụ nằm ở FastAPI. Chuyển tiếp /api/app/* cùng origin để
// cookie phiên (HttpOnly, SameSite=Lax) đi kèm mà không cần CORS.
const API_URL = process.env.XVAI_API_URL ?? "http://127.0.0.1:8080";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: path.resolve(__dirname),
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
  async rewrites() {
    return [{ source: "/api/app/:path*", destination: `${API_URL}/api/app/:path*` }];
  },
};

export default nextConfig;
