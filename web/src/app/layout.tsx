import type { Metadata, Viewport } from "next";
import { Be_Vietnam_Pro } from "next/font/google";

import "./globals.css";

const font = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "700"],
  variable: "--font-be-vietnam",
});

export const metadata: Metadata = {
  title: "Xưởng Video AI",
  description: "Biến clip sản phẩm thành video bán hàng 9:16 tiếng Việt",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#1D2733" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi" className={`${font.variable} h-full`}>
      <body className="min-h-full">{children}</body>
    </html>
  );
}
