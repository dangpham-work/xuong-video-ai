import path from "node:path";

import type { NextConfig } from "next";

// Web app chỉ gọi API; mọi luật nghiệp vụ nằm ở FastAPI. Chuyển tiếp /api/app/* cùng origin để
// cookie phiên (HttpOnly, SameSite=Lax) đi kèm mà không cần CORS.
// Địa chỉ này được ghi vào bản build (rewrites tính lúc build): Docker truyền qua build arg.
const API_URL = process.env.XVAI_API_URL ?? "http://127.0.0.1:8080";

const nextConfig: NextConfig = {
  // Nút chỉ báo của Next (chỉ có khi dev) nằm góc dưới trái, đè lên thanh menu dưới trên điện thoại (T6.13).
  // Lỗi vẫn hiện lớp phủ như cũ.
  devIndicators: false,
  output: "standalone", // ảnh Docker gọn: chỉ server.js và gói cần chạy (T2.13)
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: path.resolve(__dirname),
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"], as: "*.css" },
    },
  },
  async rewrites() {
    return [
      { source: "/api/app/:path*", destination: `${API_URL}/api/app/:path*` },
      // API đối tác (T5.2): gọi bằng khóa API, không dùng cookie.
      { source: "/api/open/:path*", destination: `${API_URL}/api/open/:path*` },
      // Máy chủ MCP (T6.12): trợ lý AI gọi bằng khóa API.
      { source: "/mcp", destination: `${API_URL}/mcp` },
    ];
  },
};

export default nextConfig;
