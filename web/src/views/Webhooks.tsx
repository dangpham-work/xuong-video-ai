"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { DevTabs } from "@/components/DevTabs";
import { ErrorNote, QuietButton } from "@/components/ui";
import { api, errorText, type WebhookInfo } from "@/lib/api";

const STATUS: Record<string, [string, string]> = {
  succeeded: ["Thành công", "bg-done/10 text-done"], failed: ["Thất bại", "bg-fail/10 text-fail"], pending: ["Đang gửi lại", "bg-tape-wash text-tape-deep"],
};
const FILTERS = [["all", "Tất cả"], ["succeeded", "Thành công"], ["failed", "Thất bại"]] as const;

/** Trang Webhook (Figma 17): khóa bí mật ký request, lịch gửi lại, các lần gửi gần đây. */
export function Webhooks() {
  const { wid } = useParams<{ wid: string }>();
  const [info, setInfo] = useState<WebhookInfo | null>(null);
  const [secret, setSecret] = useState("");
  const [error, setError] = useState("");
  const [rotating, setRotating] = useState(false);
  const [filter, setFilter] = useState<(typeof FILTERS)[number][0]>("all");

  const load = useCallback(() => api<WebhookInfo>(`/w/${wid}/webhook`).then(setInfo), [wid]);
  useEffect(() => { load().catch((e) => setError(errorText(e))); }, [load]);

  async function reveal() {
    setError("");
    try {
      setSecret(secret ? "" : (await api<{ secret: string }>(`/w/${wid}/webhook/reveal`, { method: "POST" })).secret);
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function rotate() {
    setError("");
    try {
      const r = await api<{ secret: string }>(`/w/${wid}/webhook/rotate`, { method: "POST" });
      setSecret(r.secret);
      setRotating(false);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  const owner = info?.role === "owner";
  const rows = info?.deliveries.filter((d) => filter === "all" || d.status === filter) ?? [];
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-ink-mute">Nhà phát triển</p>
        <h1 className="text-2xl font-bold">Webhook</h1>
        <p className="text-ink-soft">Đặt webhook_url khi tạo job qua API. Xưởng gửi POST tới địa chỉ đó khi job xong hoặc lỗi, kèm chữ ký để bạn biết chắc là Xưởng gửi.</p>
      </div>
      <DevTabs />
      <ErrorNote>{error}</ErrorNote>

      {info && (
        <div className="flex flex-col gap-3 rounded-md border border-line bg-white p-4">
          <h2 className="font-bold">Khóa bí mật ký webhook</h2>
          <p className="text-sm text-ink-soft">Dùng để kiểm đầu đề X-Xvai-Signature. Đổi khóa khi nghi bị lộ, rồi cập nhật máy chủ của bạn.</p>
          {info.secret_hint === null ? (
            <p className="text-sm text-fail">Máy chủ chưa cấu hình khóa gốc cho webhook. Hãy báo quản trị viên.</p>
          ) : (
            <>
              <code data-testid="khoa-webhook" className="break-all rounded-md border border-line bg-paper px-3 py-2.5 font-mono text-sm">
                {secret || info.secret_hint}
              </code>
              {owner && (
                <div className="flex flex-wrap items-center gap-2">
                  <button type="button" onClick={reveal} className="h-10 rounded-md bg-paper px-4 text-sm font-bold">{secret ? "Ẩn" : "Hiện"}</button>
                  {secret && <button type="button" onClick={() => navigator.clipboard.writeText(secret)} className="h-10 rounded-md bg-paper px-4 text-sm font-bold">Chép</button>}
                  <button type="button" onClick={() => setRotating(true)} className="h-10 rounded-md border-[1.5px] border-ink px-4 text-sm font-bold">Đổi khóa</button>
                </div>
              )}
              <p className="text-sm text-ink-mute">
                {info.rotated_at ? `Lần đổi gần nhất: ${new Date(info.rotated_at).toLocaleString("vi-VN")}` : "Chưa đổi khóa lần nào."}
              </p>
            </>
          )}
        </div>
      )}

      {info && (
        <div className="flex flex-col gap-2 rounded-md border border-line bg-white p-4">
          <h2 className="font-bold">Gửi lại tự động</h2>
          <p className="flex flex-wrap gap-2">
            {info.retry_minutes.map((m, i) => (
              <span key={m} className="rounded-md bg-tape-wash px-2.5 py-1 text-sm font-medium">Lần {i + 1}: sau {m} phút</span>
            ))}
          </p>
          <p className="text-sm text-ink-soft">Không nhận 2xx trong 10 giây thì tính là lỗi. Hết {info.retry_minutes.length} lần thì ghi Thất bại.</p>
        </div>
      )}

      {info && (
        <div className="flex flex-col gap-3">
          <h2 className="font-bold">Lần gửi gần đây</h2>
          <div role="group" aria-label="Lọc lần gửi" className="flex flex-wrap gap-2">
            {FILTERS.map(([v, l]) => (
              <button key={v} type="button" onClick={() => setFilter(v)} aria-pressed={filter === v}
                className={`h-9 rounded-md px-3 text-sm font-medium ${filter === v ? "bg-ink text-paper" : "border border-line text-ink-soft"}`}>{l}</button>
            ))}
          </div>
          {rows.length === 0 ? (
            <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
              Chưa có lần gửi nào. Tạo job qua API kèm webhook_url để nhận thông báo.
            </p>
          ) : (
            <ul aria-label="Lần gửi webhook" className="divide-y divide-line rounded-md border border-line bg-white">
              {rows.map((d) => {
                const [label, cls] = STATUS[d.status];
                return (
                  <li key={d.id} className="flex flex-col gap-1 px-4 py-3">
                    <span className="flex items-center justify-between gap-2 text-sm font-medium">
                      {new Date(d.created_at).toLocaleString("vi-VN")}
                      <span className={`rounded px-1.5 py-0.5 text-xs font-bold ${cls}`}>
                        {d.response_code ? `${d.response_code} · ` : ""}{label}{d.status === "pending" ? ` ${d.attempts}/${info.retry_minutes.length}` : ""}
                      </span>
                    </span>
                    <span className="font-mono text-xs">{d.event} · {d.job_id?.slice(0, 8)}</span>
                    <span className="truncate text-sm text-ink-soft">{d.url}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}

      {rotating && (
        <div className="fixed inset-0 z-20 flex items-end justify-center bg-ink/50 p-4 sm:items-center">
          <div role="dialog" aria-modal="true" aria-labelledby="doi-khoa" className="flex w-full max-w-md flex-col gap-4 rounded-xl bg-white p-6">
            <h2 id="doi-khoa" className="text-lg font-bold">Đổi khóa bí mật webhook?</h2>
            <p className="text-ink-soft">Khóa cũ hết hiệu lực ngay. Máy chủ của bạn sẽ báo sai chữ ký tới khi cập nhật khóa mới.</p>
            <div className="flex justify-end gap-2">
              <QuietButton onClick={() => setRotating(false)}>Giữ khóa cũ</QuietButton>
              <button type="button" onClick={rotate} className="h-12 rounded-md bg-ink px-5 font-bold text-paper">Đổi khóa</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
