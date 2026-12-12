"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { CodeBlock, Method } from "@/components/CodeBlock";
import { DevTabs } from "@/components/DevTabs";
import { useSession } from "@/components/Session";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, day, errorText, type ApiCall, type ApiKeyList, type ApiKeyRow } from "@/lib/api";

const ago = (iso: string | null) => (iso ? new Date(iso).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" }) : "Chưa dùng");

/** Trang Khóa API (Figma 16, 16b): tạo khóa (hiện đủ một lần), xem, thu hồi. */
export function ApiKeys() {
  const { wid } = useParams<{ wid: string }>();
  const { me } = useSession();
  const ws = me.workspaces.find((w) => w.id === wid);
  const [data, setData] = useState<ApiKeyList | null>(null);
  const [error, setError] = useState("");
  const [fresh, setFresh] = useState<{ name: string; secret: string } | null>(null);
  const [confirming, setConfirming] = useState<ApiKeyRow | null>(null);

  const load = useCallback(() => api<ApiKeyList>(`/w/${wid}/api-keys`).then(setData), [wid]);
  useEffect(() => { load().catch((e) => setError(errorText(e))); }, [load]);

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const name = String(new FormData(form).get("name") ?? "");
    setError("");
    try {
      const r = await api<{ key: ApiKeyRow; secret: string }>(`/w/${wid}/api-keys`, { method: "POST", body: JSON.stringify({ name }) });
      form.reset();
      setFresh({ name: r.key.name, secret: r.secret });
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function revoke(k: ApiKeyRow) {
    setError("");
    try {
      await api(`/w/${wid}/api-keys/${k.id}`, { method: "DELETE" });
      setConfirming(null);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  const active = data?.keys.filter((k) => !k.revoked_at) ?? [];
  const owner = data?.role === "owner";
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <p className="text-sm font-medium text-ink-mute">API &amp; MCP</p>
        <h1 className="text-2xl font-bold">Khóa API</h1>
        <p className="text-ink-soft">Dùng khóa để gọi Xưởng từ máy chủ của bạn hoặc từ trợ lý AI qua MCP. Credit trừ chung ví với web.</p>
      </div>
      <DevTabs />
      <ErrorNote>{error}</ErrorNote>

      {data && (
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[["Gói", ws?.plan_name ?? "Chưa có gói"], ["Credit còn", String(ws?.balance ?? "…")],
            ["Job cùng lúc", `${data.concurrency.running} chạy, ${data.concurrency.queued} chờ`], ["Khóa đang dùng", `${active.length} / ${data.max_active}`]]
            .map(([k, v]) => (
              <div key={k} className="flex flex-col gap-1 rounded-md border border-line bg-white px-4 py-3">
                <dt className="text-sm text-ink-soft">{k}</dt>
                <dd className="font-bold">{v}</dd>
              </div>
            ))}
        </dl>
      )}

      {data && !data.allowed && (
        <div role="status" className="flex flex-col items-start gap-2 rounded-md bg-tape-wash px-4 py-3">
          <p className="font-medium">{data.reason}</p>
          <Link href={`/w/${wid}/vi`} className="text-sm font-bold underline underline-offset-4">Xem các gói</Link>
        </div>
      )}

      {data?.allowed && owner && (
        <form onSubmit={create} className="flex flex-col gap-3 rounded-md border border-line bg-white p-4 sm:flex-row sm:items-end">
          <div className="flex-1"><Field label="Tên khóa mới" name="name" placeholder="Ví dụ: Máy chủ shop" required maxLength={64} /></div>
          <PrimaryButton type="submit" disabled={active.length >= data.max_active}>Tạo khóa mới</PrimaryButton>
        </form>
      )}
      {data?.allowed && !owner && <p className="text-sm text-ink-soft">Chỉ chủ shop tạo và thu hồi được khóa.</p>}

      <div className="flex flex-col gap-2">
        <h2 className="font-bold">Các khóa của shop</h2>
        {data && data.keys.length === 0 && (
          <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">Chưa có khóa nào.</p>
        )}
        {data && data.keys.length > 0 && (
          <ul aria-label="Khóa API" className="divide-y divide-line rounded-md border border-line bg-white">
            {data.keys.map((k) => (
              <li key={k.id} className={`flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:gap-4 ${k.revoked_at ? "opacity-60" : ""}`}>
                <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="flex items-center gap-2 font-bold">
                    {k.name}
                    {k.revoked_at
                      ? <span className="rounded bg-fail/10 px-1.5 py-0.5 text-xs font-bold text-fail">Đã thu hồi</span>
                      : <span className="rounded bg-done/10 px-1.5 py-0.5 text-xs font-bold text-done">Đang dùng</span>}
                  </span>
                  <code className="font-mono text-sm">{k.hint}</code>
                  <span className="text-sm text-ink-soft">Tạo {day(k.created_at)} · Dùng gần nhất: {ago(k.last_used_at)}</span>
                </div>
                {owner && !k.revoked_at && (
                  <button type="button" onClick={() => setConfirming(k)} aria-label={`Thu hồi khóa ${k.name}`}
                    className="h-10 rounded-md border-[1.5px] border-ink px-4 text-sm font-bold">Thu hồi</button>
                )}
              </li>
            ))}
          </ul>
        )}
        <p className="text-sm text-ink-soft">Xưởng chỉ lưu bản băm của khóa nên không xem lại được khóa đầy đủ. Mất khóa thì thu hồi rồi tạo khóa mới.</p>
      </div>

      <div className="flex flex-col gap-3 rounded-md bg-ink p-4 text-paper">
        <h2 className="font-bold">Gọi thử trong một phút</h2>
        <p className="text-sm text-ink-mute">Đặt khóa vào biến XVAI_API_KEY rồi chạy lệnh dưới. Thấy số dư là khóa đã chạy.</p>
        <CodeBlock title="cURL" code={'curl $XVAI_URL/api/open/v1/balance \\\n  -H "Authorization: Bearer $XVAI_API_KEY"'} />
      </div>

      {data && <RecentCalls calls={data.recent_calls} month={data.calls_this_month} />}

      {fresh && <NewKeyDialog name={fresh.name} secret={fresh.secret} onClose={() => setFresh(null)} />}
      {confirming && (
        <div className="fixed inset-0 z-20 flex items-end justify-center bg-ink/50 p-4 sm:items-center">
          <div role="dialog" aria-modal="true" aria-labelledby="thu-hoi" className="flex w-full max-w-md flex-col gap-4 rounded-xl bg-white p-6">
            <h2 id="thu-hoi" className="text-lg font-bold">Thu hồi khóa &quot;{confirming.name}&quot;?</h2>
            <p className="text-ink-soft">Mọi máy chủ đang dùng khóa này sẽ bị từ chối ngay. Việc này không hoàn tác được.</p>
            <div className="flex justify-end gap-2">
              <QuietButton onClick={() => setConfirming(null)}>Giữ lại</QuietButton>
              <button type="button" onClick={() => revoke(confirming)} className="h-12 rounded-md bg-fail px-5 font-bold text-white">Thu hồi khóa</button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

function NewKeyDialog({ name, secret, onClose }: { name: string; secret: string; onClose: () => void }) {
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(secret).then(() => setCopied(true), () => setCopied(false));
  }
  return (
    <div className="fixed inset-0 z-20 flex items-end justify-center bg-ink/50 sm:items-center sm:p-4">
      <div role="dialog" aria-modal="true" aria-labelledby="khoa-moi"
        className="flex w-full max-w-lg flex-col gap-4 rounded-t-2xl bg-white p-6 sm:rounded-xl">
        <h2 id="khoa-moi" className="text-lg font-bold">Đã tạo khóa &quot;{name}&quot;</h2>
        <p className="rounded-md bg-tape-wash px-3 py-2 text-sm font-medium">
          Chép và cất khóa ngay. Đóng hộp thoại này thì bạn không xem lại được khóa đầy đủ nữa.
        </p>
        <div className="flex flex-col gap-2 rounded-md border border-line bg-paper p-3">
          <code data-testid="khoa-moi" className="break-all font-mono text-sm">{secret}</code>
          <button type="button" onClick={copy} className="h-10 rounded-md bg-ink px-4 text-sm font-bold text-paper">{copied ? "Đã chép" : "Chép khóa"}</button>
        </div>
        <label className="flex items-center gap-3 text-sm font-medium">
          <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} className="size-5" />
          Tôi đã cất khóa ở nơi an toàn
        </label>
        <PrimaryButton onClick={onClose} disabled={!saved}>Xong, đóng lại</PrimaryButton>
      </div>
    </div>
  );
}

/** Nhật ký gọi API (T5.2): chỉ dòng tóm tắt, giữ 30 ngày. Giúp đối tác tự xem lỗi khi tích hợp. */
function RecentCalls({ calls, month }: { calls: ApiCall[]; month: number }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="font-bold">Gọi gần đây</h2>
        <span className="text-sm text-ink-soft">{month.toLocaleString("vi-VN")} lượt gọi tháng này</span>
      </div>
      {calls.length === 0 ? (
        <p className="rounded-md border border-dashed border-line px-4 py-6 text-center text-ink-soft">Chưa có lượt gọi nào bằng khóa API.</p>
      ) : (
        <ul aria-label="Lượt gọi API gần đây" className="divide-y divide-line rounded-md border border-line bg-white font-mono text-sm">
          {calls.map((c, i) => (
            <li key={i} className="flex items-center gap-3 px-4 py-2">
              <Method m={c.method} />
              <span className="min-w-0 flex-1 truncate">{c.path}</span>
              <span className={`font-bold ${c.status < 400 ? "text-done" : "text-fail"}`}>{c.status}</span>
              <span className="hidden w-28 text-right font-sans text-ink-soft sm:inline">{ago(c.created_at)}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="text-sm text-ink-soft">Chỉ ghi phương thức, đường dẫn, mã trả về và thời điểm; không lưu nội dung gửi lên. Giữ 30 ngày.</p>
    </div>
  );
}
