"use client";

import { useParams } from "next/navigation";

import { useSession } from "@/components/Session";

export function WorkspaceHome() {
  const { me } = useSession();
  const { wid } = useParams<{ wid: string }>();
  const ws = me.workspaces.find((w) => w.id === wid);
  if (!ws) return <p className="text-ink-soft">Không tìm thấy shop này trong tài khoản của bạn.</p>;
  return (
    <section className="flex flex-col gap-6">
      <div className="flex items-end justify-between gap-4">
        <h1 className="text-2xl font-bold leading-tight">{ws.name}</h1>
        <p className="shrink-0 text-ink-soft"><span className="font-bold text-ink">{ws.balance.toLocaleString("vi-VN")}</span> credit</p>
      </div>
      <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
        Chưa có video nào. Tạo video đầu tiên từ clip sản phẩm của bạn.
      </p>
    </section>
  );
}
