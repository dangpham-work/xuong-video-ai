"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { api, type Me } from "@/lib/api";

/** Đang đăng nhập mà mở trang giới thiệu thì vào thẳng shop đầu tiên. */
export function EnterIfSignedIn() {
  const router = useRouter();
  useEffect(() => {
    api<Me>("/auth/me").then((me) => router.replace(`/w/${me.workspaces[0].id}`)).catch(() => undefined);
  }, [router]);
  return null;
}
