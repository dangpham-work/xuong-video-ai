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

/** Menu ngang thay cho thanh bên (Figma: component "Thanh trên ứng dụng"). "Công cụ" xổ xuống các việc làm video. */
function AppNav({ wid }: { wid: string }) {
  const path = usePathname();
  const base = `/w/${wid}`;
  const link = (href: string, label: string, active: boolean) => (
    <Link key={href} href={href} aria-current={active ? "page" : undefined}
      className={`border-b-2 py-1.5 ${active ? "border-tape font-bold text-tape" : "border-transparent font-medium hover:text-tape"}`}>{label}</Link>
  );
  const inTools = path.startsWith(`${base}/tao`) || path.startsWith(`${base}/giong`) || path.startsWith(`${base}/shop`) || path.startsWith(`${base}/san-pham`);
  return (
    <nav aria-label="Ứng dụng" className="order-last flex w-full flex-wrap items-center gap-x-5 text-sm md:order-none md:w-auto">
      {link(base, "Tổng quan", path === base)}
      <details key={path} className="group relative">
        <summary className={`flex cursor-pointer list-none items-center gap-1 border-b-2 py-1.5 ${inTools ? "border-tape font-bold text-tape" : "border-transparent font-medium"}`}>
          Công cụ<span aria-hidden className="text-xs transition-transform group-open:rotate-180">▾</span>
        </summary>
        <div className="absolute left-0 z-30 mt-1 flex w-56 flex-col rounded-md bg-white p-1 text-ink shadow-lg">
          <Link href={`${base}/tao`} className="rounded px-3 py-2 hover:bg-tape-wash">Chọn loại video</Link>
          <Link href={`${base}/giong`} className="rounded px-3 py-2 hover:bg-tape-wash">Giọng đọc của shop</Link>
          <Link href={`${base}/shop`} className="rounded px-3 py-2 hover:bg-tape-wash">Hồ sơ shop</Link>
          <Link href={`${base}/san-pham`} className="rounded px-3 py-2 hover:bg-tape-wash">Sản phẩm</Link>
        </div>
      </details>
      {link(`${base}/vi`, "Ví credit", path === `${base}/vi`)}
      {link(`${base}/api`, "API & MCP", path === `${base}/api` || path === `${base}/webhook`)}
    </nav>
  );
}
