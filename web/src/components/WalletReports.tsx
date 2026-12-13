"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, vnd } from "@/lib/api";

type Usage = { days: { date: string; used: number }[]; total: number };
type Paid = { id: string; code: string; amount_vnd: number; credits: number; plan_id: string | null; paid_at: string | null };

const dm = (iso: string) => { const [, m, d] = iso.split("-"); return `${d}/${m}`; };

/** Credit đã dùng 14 ngày (Figma khung 13): cột đơn giản, mỗi cột có nhãn đọc được bằng trình đọc màn hình. */
export function UsageChart({ wid, refresh }: { wid: string; refresh: number }) {
  const [usage, setUsage] = useState<Usage | null>(null);
  useEffect(() => { api<Usage>(`/w/${wid}/wallet/usage?days=14`).then(setUsage).catch(() => setUsage(null)); }, [wid, refresh]);
  if (!usage) return null;
  const max = Math.max(1, ...usage.days.map((d) => d.used));
  return (
    <section aria-label="Credit đã dùng 14 ngày" className="flex flex-col gap-2 rounded-md bg-white p-4">
      <div className="flex items-baseline justify-between">
        <h2 className="font-bold">Credit đã dùng 14 ngày</h2>
        <span className="text-sm text-ink-soft">Tổng {usage.total.toLocaleString("vi-VN")} credit</span>
      </div>
      <ol className="flex h-32 items-end gap-1">
        {usage.days.map((d) => (
          <li key={d.date} className="flex h-full flex-1 flex-col justify-end" title={`${dm(d.date)}: ${d.used} credit`}>
            <span className="sr-only">{dm(d.date)}: {d.used} credit</span>
            <span aria-hidden className={`block w-full rounded-t-sm ${d.used ? "bg-ink" : "bg-line"}`}
              style={{ height: `${d.used ? Math.max(4, (d.used / max) * 100) : 2}%` }} />
          </li>
        ))}
      </ol>
      <div aria-hidden className="flex justify-between text-xs text-ink-soft">
        <span>{dm(usage.days[0].date)}</span><span>Hôm nay</span>
      </div>
    </section>
  );
}

/** Tải lịch sử CSV và phiếu thu của các lần đã trả tiền. */
export function Receipts({ wid, refresh }: { wid: string; refresh: number }) {
  const [paid, setPaid] = useState<Paid[]>([]);
  useEffect(() => { api<{ payments: Paid[] }>(`/w/${wid}/payments`).then((r) => setPaid(r.payments)).catch(() => undefined); }, [wid, refresh]);
  return (
    <section aria-label="Hóa đơn và lịch sử" className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-bold">Phiếu thu</h2>
        <a href={`/api/app/w/${wid}/wallet/export.csv`} download className="text-sm font-bold underline underline-offset-4">
          Tải lịch sử (CSV)
        </a>
      </div>
      {paid.length === 0 ? <p className="text-sm text-ink-soft">Chưa có lần thanh toán nào.</p> : (
        <ul className="divide-y divide-line border-y border-line">
          {paid.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
              <span>
                {vnd(p.amount_vnd)} · {p.credits} credit
                <span className="block text-ink-soft">{p.paid_at ? new Date(p.paid_at).toLocaleDateString("vi-VN") : ""} · {p.code}</span>
              </span>
              <Link href={`/w/${wid}/vi/phieu-thu/${p.id}`} className="font-bold underline underline-offset-4">Xem phiếu thu</Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
