"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { api, type Me } from "@/lib/api";

// Trang gốc: có phiên thì vào shop đầu tiên, không thì sang đăng nhập.
export default function Home() {
  const router = useRouter();
  useEffect(() => {
    api<Me>("/auth/me")
      .then((me) => router.replace(`/w/${me.workspaces[0].id}`))
      .catch(() => router.replace("/dang-nhap"));
  }, [router]);
  return <p className="p-6 text-ink-soft">Đang mở…</p>;
}
