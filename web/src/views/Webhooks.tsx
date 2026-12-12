"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { DevTabs } from "@/components/DevTabs";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, errorText, type WebhookDelivery, type WebhookInfo } from "@/lib/api";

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

  const [sent, setSent] = useState<WebhookDelivery | null>(null);
  const [testError, setTestError] = useState("");
  const [busy, setBusy] = useState("");

  async function sendTest(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setTestError("");
    setSent(null);
    setBusy("test");
    try {
      const url = String(new FormData(e.currentTarget).get("url") ?? "");
      const r = await api<{ delivery: WebhookDelivery }>(`/w/${wid}/webhook/test`, { method: "POST", body: JSON.stringify({ url }) });
      setSent(r.delivery);
      await load();
    } catch (err) {
      setTestError(errorText(err));
    } finally {
      setBusy("");
    }
  }

  async function resend(d: WebhookDelivery) {
    setError("");
    setBusy(d.id);
    try {
      await api(`/w/${wid}/webhook/deliveries/${d.id}/resend`, { method: "POST" });
      await load();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy("");
    }
  }

  const owner = info?.role === "owner";
  const rows = info?.deliveries.filter((d) => filter === "all" || d.status === filter) ?? [];
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-ink-mute">API &amp; MCP</p>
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

      {info && owner && info.secret_hint !== null && (
        <form onSubmit={sendTest} className="flex flex-col gap-3 rounded-md border border-line bg-white p-4">
          <h2 className="font-bold">Gửi sự kiện thử</h2>
          <p className="text-sm text-ink-soft">Xưởng gửi ngay một sự kiện <code className="font-mono">ping</code> có chữ ký thật, để bạn kiểm máy chủ nhận. Không gửi lại khi lỗi.</p>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="flex-1"><Field label="Địa chỉ nhận" name="url" type="url" placeholder="https://shop-cua-ban.vn/hooks/xvai" required /></div>
            <PrimaryButton type="submit" disabled={busy === "test"}>{busy === "test" ? "Đang gửi…" : "Gửi sự kiện thử"}</PrimaryButton>
          </div>
          <ErrorNote>{testError}</ErrorNote>
          {sent && (
            <p role="status" className={`text-sm font-medium ${sent.status === "succeeded" ? "text-done" : "text-fail"}`}>
              {sent.status === "succeeded"
                ? `Máy chủ của bạn đã nhận (mã ${sent.response_code}, ${sent.duration_ms} ms).`
                : sent.response_code ? `Máy chủ trả mã ${sent.response_code}, chưa phải 2xx.` : "Không kết nối được tới địa chỉ này trong 10 giây."}
            </p>
          )}
        </form>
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
              Chưa có lần gửi nào. Tạo job qua API kèm webhook_url, hoặc gửi sự kiện thử ở trên.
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
                    <span className="font-mono text-xs">{d.event}{d.job_id ? ` · ${d.job_id.slice(0, 8)}` : ""}</span>
                    <span className="truncate text-sm text-ink-soft">{d.url}</span>
                    <span className="flex flex-wrap items-center gap-3">
                      {d.payload && (
                        <details className="text-sm">
                          <summary className="cursor-pointer font-medium text-ink-soft">Nội dung đã gửi</summary>
                          <pre className="mt-1 overflow-x-auto rounded bg-paper p-2 font-mono text-xs">{JSON.stringify(d.payload, null, 2)}</pre>
                        </details>
                      )}
                      {owner && d.status !== "pending" && (
                        <button type="button" onClick={() => resend(d)} disabled={busy === d.id} aria-label={`Gửi lại ${d.event} lúc ${new Date(d.created_at).toLocaleString("vi-VN")}`}
                          className="ml-auto h-9 rounded-md border-[1.5px] border-ink px-3 text-sm font-bold">{busy === d.id ? "Đang gửi…" : "Gửi lại"}</button>
                      )}
                    </span>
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
