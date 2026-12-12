"use client";

import Link from "next/link";
import { useParams, usePathname, useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, type Workspace } from "@/lib/api";

const ADD = "__add__";

export function Shell({ children }: { children: ReactNode }) {
  const { me, reload } = useSession();
  const { wid } = useParams<{ wid: string }>();
  const router = useRouter();
  const path = usePathname();
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    router.replace("/dang-nhap");
  }

  async function addShop(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const name = String(new FormData(e.currentTarget).get("name") ?? "");
    try {
      const ws = await api<Workspace>("/workspaces", { method: "POST", body: JSON.stringify({ name }) });
      await reload();
      setAdding(false);
      router.push(`/w/${ws.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
    }
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="bg-ink text-paper">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2">
          <Link href={`/w/${wid}`} className="shrink-0"><span className="inline-block -rotate-2 bg-tape px-2 py-0.5 font-bold text-ink">Xưởng Video AI</span></Link>
          <AppNav wid={wid} />
          <div className="ml-auto flex min-w-0 items-center gap-3">
            {/* Trang chủ shop đã hiện số dư to, không lặp lại ở đây. */}
            {path !== `/w/${wid}` && <Link href={`/w/${wid}/vi`} className="hidden shrink-0 items-center gap-1.5 rounded-md bg-ink-2 px-3 py-1.5 text-sm font-bold sm:flex">
              <span aria-hidden className="size-2 rounded-full bg-tape" />{(me.workspaces.find((w) => w.id === wid)?.balance ?? 0).toLocaleString("vi-VN")} credit
            </Link>}
            <label htmlFor="shop" className="sr-only">Shop đang làm</label>
            <select id="shop" value={adding ? ADD : wid}
              onChange={(e) => (e.target.value === ADD ? setAdding(true) : (setAdding(false), router.push(`/w/${e.target.value}`)))}
              className="min-w-0 max-w-44 truncate rounded-md border-[1.5px] border-ink-2 bg-transparent px-2 py-1.5 text-sm font-medium">
              {me.workspaces.map((ws) => <option key={ws.id} value={ws.id} className="text-ink">{ws.name}</option>)}
              <option value={ADD} className="text-ink">+ Thêm shop</option>
            </select>
            {me.role === "admin" && <Link href="/quan-tri" className="text-sm font-medium underline-offset-4 hover:underline">Quản trị</Link>}
            <QuietButton onClick={logout}>Đăng xuất</QuietButton>
          </div>
        </div>
      </header>
      {adding && (
        <form onSubmit={addShop} className="mx-auto flex w-full max-w-3xl flex-col gap-3 border-b border-line px-4 py-4">
          <Field label="Tên shop mới" name="name" required autoFocus />
          <ErrorNote>{error}</ErrorNote>
          <div className="flex gap-2">
            <PrimaryButton type="submit">Thêm shop</PrimaryButton>
            <QuietButton type="button" onClick={() => setAdding(false)}>Bỏ qua</QuietButton>
          </div>
        </form>
      )}
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-6">{children}</main>
    </div>
  );
}

/** Menu theo Figma (khung 03–13): đủ mục, mục đang mở gạch chân vàng. Điện thoại: một hàng cuộn ngang. */
function AppNav({ wid }: { wid: string }) {
  const path = usePathname();
  const base = `/w/${wid}`;
  const items: [string, string, string[]][] = [
    [base, "Tổng quan", []],
    [`${base}/tao`, "Tạo video", [`${base}/tao`, `${base}/jobs`]],
    [`${base}/hang-loat`, "Hàng loạt", [`${base}/hang-loat`]],
    [`${base}/thu-vien`, "Thư viện", [`${base}/thu-vien`]],
    [`${base}/san-pham`, "Sản phẩm", [`${base}/san-pham`]],
    [`${base}/giong`, "Giọng đọc", [`${base}/giong`]],
    [`${base}/vi`, "Ví credit", [`${base}/vi`]],
    [`${base}/shop`, "Cài đặt shop", [`${base}/shop`]],
    [`${base}/api`, "API & MCP", [`${base}/api`, `${base}/webhook`]],
  ];
  return (
    <nav aria-label="Ứng dụng" className="order-last -mx-4 flex w-[calc(100%+2rem)] items-center gap-x-5 overflow-x-auto px-4 text-sm md:order-none md:mx-0 md:w-auto md:flex-wrap md:overflow-visible md:px-0">
      {items.map(([href, label, prefixes]) => {
        const active = href === base ? path === base : prefixes.some((p) => path.startsWith(p));
        return (
          <Link key={label} href={href} aria-current={active ? "page" : undefined}
            className={`shrink-0 border-b-2 py-1.5 ${active ? "border-tape font-bold text-tape" : "border-transparent font-medium hover:text-tape"}`}>
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
