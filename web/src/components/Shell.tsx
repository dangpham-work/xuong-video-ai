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
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-24 pt-6 md:pb-6">{children}</main>
      <BottomNav wid={wid} />
    </div>
  );
}

type NavItem = { href: string; label: string; prefixes: string[]; icon: string };

function navItems(wid: string): NavItem[] {
  const base = `/w/${wid}`;
  return [
    { href: base, label: "Tổng quan", prefixes: [], icon: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" },
    { href: `${base}/tao`, label: "Tạo video", prefixes: [`${base}/tao`, `${base}/jobs`], icon: "M12 5v14M5 12h14" },
    { href: `${base}/hang-loat`, label: "Hàng loạt", prefixes: [`${base}/hang-loat`], icon: "" },
    { href: `${base}/thu-vien`, label: "Thư viện", prefixes: [`${base}/thu-vien`], icon: "M4 5h16v14H4zM10 9l5 3-5 3z" },
    { href: `${base}/san-pham`, label: "Sản phẩm", prefixes: [`${base}/san-pham`], icon: "" },
    { href: `${base}/giong`, label: "Giọng đọc", prefixes: [`${base}/giong`], icon: "" },
    { href: `${base}/vi`, label: "Ví credit", prefixes: [`${base}/vi`], icon: "M3 7h18v12H3zM16 13h2M3 7l3-3h12" },
    { href: `${base}/shop`, label: "Cài đặt shop", prefixes: [`${base}/shop`, `${base}/thiet-lap`], icon: "" },
    { href: `${base}/api`, label: "API & MCP", prefixes: [`${base}/api`, `${base}/webhook`], icon: "" },
  ];
}

const isActive = (item: NavItem, path: string, base: string) =>
  item.href === base ? path === base : item.prefixes.some((p) => path.startsWith(p));

/** Menu máy tính theo Figma (khung 03–13): đủ mục, mục đang mở gạch chân vàng. Điện thoại dùng BottomNav. */
function AppNav({ wid }: { wid: string }) {
  const path = usePathname();
  return (
    <nav aria-label="Ứng dụng" className="hidden items-center gap-x-5 text-sm md:flex md:flex-wrap">
      {navItems(wid).map((item) => {
        const active = isActive(item, path, `/w/${wid}`);
        return (
          <Link key={item.label} href={item.href} aria-current={active ? "page" : undefined}
            className={`shrink-0 border-b-2 py-1.5 ${active ? "border-tape font-bold text-tape" : "border-transparent font-medium hover:text-tape"}`}>
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

/** Điện thoại (Figma trang "Điện thoại"): thanh dưới 4 mục chính và "Thêm" mở các mục còn lại. */
export function BottomNav({ wid }: { wid: string }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const base = `/w/${wid}`;
  const items = navItems(wid);
  const main = items.filter((i) => i.icon);
  const rest = items.filter((i) => !i.icon);
  const restActive = rest.some((i) => isActive(i, path, base));
  return (
    <>
      {open && (
        <div role="dialog" aria-modal="true" aria-label="Các mục khác" className="fixed inset-0 z-30 flex flex-col justify-end bg-ink/40 md:hidden"
          onClick={() => setOpen(false)}>
          <ul className="flex flex-col rounded-t-xl bg-paper px-4 pb-24 pt-3" onClick={(e) => e.stopPropagation()}>
            {rest.map((item) => (
              <li key={item.label}>
                <Link href={item.href} onClick={() => setOpen(false)} aria-current={isActive(item, path, base) ? "page" : undefined}
                  className={`flex h-12 items-center border-b border-line text-base ${isActive(item, path, base) ? "font-bold text-tape-deep" : "font-medium"}`}>
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
      <nav aria-label="Menu chính" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-line bg-paper pb-[env(safe-area-inset-bottom)] md:hidden">
        {main.map((item) => {
          const active = isActive(item, path, base) && !open;
          return (
            <Link key={item.label} href={item.href} aria-current={active ? "page" : undefined} onClick={() => setOpen(false)}
              className={`flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] ${active ? "font-bold text-ink" : "font-medium text-ink-soft"}`}>
              <svg aria-hidden viewBox="0 0 24 24" className={`size-5 ${active ? "text-tape-deep" : ""}`} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round">
                <path d={item.icon} />
              </svg>
              {item.label}
            </Link>
          );
        })}
        <button type="button" aria-expanded={open} aria-label="Thêm mục" onClick={() => setOpen(!open)}
          className={`flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] ${open || restActive ? "font-bold text-ink" : "font-medium text-ink-soft"}`}>
          <svg aria-hidden viewBox="0 0 24 24" className="size-5" fill="currentColor"><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg>
          Thêm
        </button>
      </nav>
    </>
  );
}
