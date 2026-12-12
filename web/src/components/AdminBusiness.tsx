"use client";

import { useCallback, useEffect, useState } from "react";

import { ErrorNote, QuietButton } from "@/components/ui";
import { api, errorText, vnd } from "@/lib/api";

type Money = { revenue_vnd: number; cost_vnd: number; margin_vnd: number };
type Business = {
  days: number;
  total: Money & { done_jobs: number; failed_jobs: number; cash_in_vnd: number };
  series: (Money & { date: string })[];
  shops: (Money & { workspace_id: string; name: string; jobs: number })[];
};
type Gpu = { configured: boolean; status?: string; cost_per_hour_usd?: number | null; idle_minutes?: number | null;
  idle_stop_minutes?: number; error?: string };

const RANGES: [number, string][] = [[1, "Hôm nay"], [7, "7 ngày"], [30, "30 ngày"]];
const dm = (iso: string) => { const [, m, d] = iso.split("-"); return `${d}/${m}`; };

/** Quản trị kinh doanh (Figma khung 14): chọn kỳ, số tổng, cột doanh thu và chi phí theo ngày, lãi theo shop. */
export function AdminBusiness() {
  const [days, setDays] = useState(7);
  const [data, setData] = useState<Business | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Business>(`/admin/business?days=${days}`).then(setData).catch((e) => setError(errorText(e)));
  }, [days]);
  const max = Math.max(1, ...(data?.series ?? []).flatMap((d) => [d.revenue_vnd, d.cost_vnd]));
  return (
    <section aria-label="Kinh doanh" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-bold">Kinh doanh</h2>
        <div role="group" aria-label="Kỳ xem" className="flex gap-1">
          {RANGES.map(([d, label]) => (
            <button key={d} type="button" aria-pressed={days === d} onClick={() => setDays(d)}
              className={`h-9 rounded-full border-[1.5px] px-3 text-sm font-medium ${days === d ? "border-ink bg-ink text-paper" : "border-line bg-white"}`}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <ErrorNote>{error}</ErrorNote>
      {data && (
        <>
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-5">
            {[["Doanh thu", vnd(data.total.revenue_vnd)], ["Chi phí AI", vnd(data.total.cost_vnd)],
              ["Lãi gộp", vnd(data.total.margin_vnd)], ["Video lỗi", `${data.total.failed_jobs}/${data.total.done_jobs + data.total.failed_jobs}`],
              ["Tiền khách chuyển", vnd(data.total.cash_in_vnd)]].map(([k, v]) => (
              <div key={k} className="rounded-md bg-white p-3">
                <dt className="text-xs text-ink-soft">{k}</dt><dd className="font-bold">{v}</dd>
              </div>
            ))}
          </dl>
          {data.series.length > 1 && (
            <div className="rounded-md bg-white p-3">
              <p className="mb-2 flex gap-4 text-xs text-ink-soft">
                <span><span aria-hidden className="mr-1 inline-block size-2 bg-ink" />Doanh thu</span>
                <span><span aria-hidden className="mr-1 inline-block size-2 bg-tape" />Chi phí AI</span>
              </p>
              <ol aria-label="Theo ngày" className="flex h-32 items-end gap-0.5">
                {data.series.map((d) => (
                  <li key={d.date} className="flex h-full flex-1 items-end gap-px" title={`${dm(d.date)}: thu ${vnd(d.revenue_vnd)}, chi ${vnd(d.cost_vnd)}`}>
                    <span className="sr-only">{dm(d.date)}: doanh thu {vnd(d.revenue_vnd)}, chi phí {vnd(d.cost_vnd)}</span>
                    <span aria-hidden className="block flex-1 rounded-t-sm bg-ink" style={{ height: `${(d.revenue_vnd / max) * 100}%` }} />
                    <span aria-hidden className="block flex-1 rounded-t-sm bg-tape" style={{ height: `${(d.cost_vnd / max) * 100}%` }} />
                  </li>
                ))}
              </ol>
            </div>
          )}
          <table className="w-full text-sm">
            <caption className="sr-only">Lãi theo shop</caption>
            <thead className="text-left text-ink-soft">
              <tr><th className="py-1 font-medium">Shop</th><th className="font-medium">Video</th><th className="font-medium">Doanh thu</th><th className="font-medium">Lãi gộp</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.shops.map((s) => (
                <tr key={s.workspace_id}>
                  <td className="py-1.5">{s.name}</td><td>{s.jobs}</td><td>{vnd(s.revenue_vnd)}</td>
                  <td className={s.margin_vnd < 0 ? "font-bold text-fail" : "font-bold"}>{vnd(s.margin_vnd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {data.shops.length === 0 && <p className="text-sm text-ink-soft">Chưa có video nào trong kỳ này.</p>}
        </>
      )}
    </section>
  );
}

/** Máy GPU: trạng thái và nút tắt (chỉ Stop, không xóa ổ đĩa). */
export function AdminGpu() {
  const [gpu, setGpu] = useState<Gpu | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState(false);
  const load = useCallback(() => api<Gpu>("/admin/gpu").then(setGpu).catch((e) => setError(errorText(e))), []);
  useEffect(() => { void load(); }, [load]);
  async function stop() {
    setConfirming(false);
    setError("");
    try {
      setGpu(await api<Gpu>("/admin/gpu/stop", { method: "POST" }));
    } catch (e) {
      setError(errorText(e));
    }
  }
  if (!gpu) return null;
  const running = ["RUNNING", "STARTING", "PROVISIONING"].includes(gpu.status ?? "");
  return (
    <section aria-label="Máy GPU" className="flex flex-col gap-2 rounded-md bg-white p-4">
      <h2 className="font-bold">Máy GPU</h2>
      {!gpu.configured ? <p className="text-sm text-ink-soft">Chưa cấu hình máy GPU (RUNPOD_API_KEY, XVAI_RUNPOD_POD_ID).</p> : (
        <>
          <p className="text-sm">
            Trạng thái: <span className="font-bold">{running ? "Đang bật" : gpu.status === "EXITED" ? "Đã tắt" : gpu.status}</span>
            {gpu.cost_per_hour_usd != null && <> · {gpu.cost_per_hour_usd} USD/giờ</>}
            {gpu.idle_minutes != null && <> · rảnh {gpu.idle_minutes} phút (tự tắt sau {gpu.idle_stop_minutes} phút)</>}
          </p>
          {running && (confirming ? (
            <span className="flex gap-2">
              <QuietButton onClick={stop}>Tắt ngay</QuietButton>
              <QuietButton onClick={() => setConfirming(false)}>Thôi</QuietButton>
            </span>
          ) : <QuietButton onClick={() => setConfirming(true)}>Tắt máy GPU</QuietButton>)}
        </>
      )}
      <ErrorNote>{error}</ErrorNote>
    </section>
  );
}
