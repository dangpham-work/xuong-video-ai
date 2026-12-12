"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ErrorNote, Field, PrimaryButton } from "@/components/ui";
import { api, ApiError, INVITE_KEY, type Me } from "@/lib/api";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const isRegister = mode === "register";

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      const body = { email: form.get("email"), password: form.get("password"),
        ...(isRegister ? { workspace_name: form.get("workspace_name") } : {}) };
      const me = await api<Me>(`/auth/${isRegister ? "register" : "login"}`, { method: "POST", body: JSON.stringify(body) });
      // Bấm mua từ trang giới thiệu (/dang-ky?mua=1) thì vào thẳng chỗ chọn gói.
      const buying = new URLSearchParams(window.location.search).has("mua");
      // Mở link mời khi chưa đăng nhập (T6.9): đăng nhập xong quay lại trang nhận lời mời.
      if (sessionStorage.getItem(INVITE_KEY)) return router.replace("/moi");
      router.replace(`/w/${me.workspaces[0].id}${isRegister && buying ? "/vi" : ""}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-8 px-5 py-10">
      <div>
        <p className="mb-6 inline-block -rotate-2 bg-tape px-2 py-0.5 text-sm font-bold">Xưởng Video AI</p>
        <h1 className="text-3xl font-bold leading-tight">{isRegister ? "Tạo tài khoản cho shop" : "Đăng nhập"}</h1>
        <p className="mt-2 text-ink-soft">
          {isRegister ? "Tải clip sản phẩm lên, nhận lại video bán hàng 9:16 có giọng đọc và phụ đề."
            : "Tiếp tục làm video cho shop của bạn."}
        </p>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Mật khẩu" name="password" type="password" required
          autoComplete={isRegister ? "new-password" : "current-password"}
          hint={isRegister ? "Ít nhất 10 ký tự" : undefined} />
        {isRegister && <Field label="Tên shop" name="workspace_name" autoComplete="organization" placeholder="Shop của tôi" />}
        <ErrorNote>{error}</ErrorNote>
        <PrimaryButton type="submit" disabled={busy}>{isRegister ? "Tạo tài khoản" : "Đăng nhập"}</PrimaryButton>
        {isRegister && (
          <p className="text-sm text-ink-soft">
            Khi tạo tài khoản, bạn đồng ý với{" "}
            <Link className="underline underline-offset-4" href="/dieu-khoan">Điều khoản sử dụng</Link> và{" "}
            <Link className="underline underline-offset-4" href="/chinh-sach-bao-mat">Chính sách bảo mật</Link>.
          </p>
        )}
      </form>
      {!isRegister && (
        <Link className="-mt-4 self-start text-sm font-medium underline underline-offset-4" href="/quen-mat-khau">Quên mật khẩu?</Link>
      )}
      <p className="text-sm text-ink-soft">
        {isRegister ? "Đã có tài khoản? " : "Chưa có tài khoản? "}
        <Link className="font-medium text-ink underline underline-offset-4" href={isRegister ? "/dang-nhap" : "/dang-ky"}>
          {isRegister ? "Đăng nhập" : "Tạo tài khoản"}
        </Link>
      </p>
    </main>
  );
}
