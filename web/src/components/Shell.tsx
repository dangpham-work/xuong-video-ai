"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, type Workspace } from "@/lib/api";

const ADD = "__add__";

export function Shell({ children }: { children: ReactNode }) {
  const { me, reload } = useSession();
  const { wid } = useParams<{ wid: string }>();
  const router = useRouter();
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
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-2">
          <span aria-hidden className="h-5 w-1.5 bg-tape" />
          <label htmlFor="shop" className="sr-only">Shop đang làm</label>
          <select id="shop" value={adding ? ADD : wid}
            onChange={(e) => (e.target.value === ADD ? setAdding(true) : (setAdding(false), router.push(`/w/${e.target.value}`)))}
            className="min-w-0 flex-1 truncate rounded-md bg-transparent py-2 text-base font-medium">
            {me.workspaces.map((ws) => <option key={ws.id} value={ws.id} className="text-ink">{ws.name}</option>)}
            <option value={ADD} className="text-ink">+ Thêm shop</option>
          </select>
          {me.role === "admin" && <Link href="/quan-tri" className="text-sm font-medium underline-offset-4 hover:underline">Quản trị</Link>}
          <QuietButton onClick={logout}>Đăng xuất</QuietButton>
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
