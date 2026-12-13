"use client";

import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, errorText, type AiKeyView } from "@/lib/api";

const box = "h-12 w-full rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink";

/**
 * Khóa AI của shop (Kế hoạch 4, T4.5). Dùng ở Cài đặt shop và bước 4 của màn thiết lập.
 * Khóa chỉ đi một chiều lên máy chủ; ô nhập xóa trắng sau khi lưu, màn hình chỉ hiện 4 ký tự cuối.
 * `onSaved` (màn thiết lập): gọi khi lưu xong để sang bước sau.
 */
export function AiKeyPanel({ onSaved, alwaysShow = false }: { onSaved?: () => void; alwaysShow?: boolean }) {
  const { wid } = useParams<{ wid: string }>();
  const { me } = useSession();
  const [data, setData] = useState<AiKeyView | null>(null);
  const [provider, setProvider] = useState("gemini");
  const [key, setKey] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    api<AiKeyView>(`/w/${wid}/ai-key`).then((d) => {
      if (!live) return;
      setData(d);
      if (d.key) setProvider(d.key.provider);
    }).catch(() => live && setError("Không tải được khóa AI"));
    return () => { live = false; };
  }, [wid]);

  const owner = me?.workspaces.find((w) => w.id === wid)?.role === "owner";

  async function send(check: boolean) {
    setBusy(true);
    setError("");
    setNote("");
    try {
      const body = JSON.stringify({ provider, key });
      if (check) {
        const r = await api<{ ok: boolean; error: string | null }>(`/w/${wid}/ai-key/check`, { method: "POST", body });
        if (r.ok) setNote("Khóa dùng được.");
        else setError(`Khóa chưa dùng được: ${r.error}`);
      } else {
        setData(await api<AiKeyView>(`/w/${wid}/ai-key`, { method: "PUT", body }));
        setKey("");
        setNote("Đã lưu khóa. Video tạo từ giờ dùng khóa này.");
        onSaved?.();
      }
    } catch (err) {
      const fields = err instanceof ApiError && (err.data as { errors?: Record<string, string> } | null)?.errors;
      setError(fields ? Object.values(fields).join(". ") : errorText(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setError("");
    setNote("");
    try {
      await api(`/w/${wid}/ai-key`, { method: "DELETE" });
      setData((d) => (d ? { ...d, key: null } : d));
    } catch (err) {
      setError(errorText(err));
    }
  }

  if (!data) return error ? <ErrorNote>{error}</ErrorNote> : null;
  if (!data.own_ai_key && !data.key && !alwaysShow) return null;
  const current = data.providers.find((p) => p.id === data.key?.provider);
  const chosen = data.providers.find((p) => p.id === provider);

  return (
    <section aria-label="Khóa AI" className="flex flex-col gap-3">
      <h2 className="font-bold">Khóa AI của shop</h2>
      <p className="text-sm text-ink-soft">
        {data.own_ai_key
          ? "Gói Tự có khóa: kịch bản và tiêu đề được viết bằng khóa của bạn. Khóa lỗi thì video dùng kịch bản mẫu và Xưởng báo bạn; Xưởng không dùng khóa của mình thay."
          : "Gói hiện tại dùng khóa AI của Xưởng; khóa của bạn chỉ dùng khi đổi sang gói Tự có khóa."}
      </p>
      {data.key ? (
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <span>Đang dùng: <b>{current?.label ?? data.key.provider}</b>, khóa kết thúc bằng <code>…{data.key.last4}</code></span>
          {owner && <QuietButton onClick={remove}>Xóa khóa</QuietButton>}
        </p>
      ) : <p className="text-sm text-ink-soft">Chưa có khóa.</p>}

      {owner ? (
        <form onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); send(false); }} className="flex flex-col gap-3" noValidate>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="ai_provider" className="text-sm font-medium">Nhà cung cấp</label>
            <select id="ai_provider" value={provider} onChange={(e) => setProvider(e.target.value)} className={box}>
              {data.providers.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
            </select>
            {chosen?.help && <p className="text-sm text-ink-soft">{chosen.help}</p>}
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="ai_key" className="text-sm font-medium">{data.key ? "Khóa mới" : "Khóa AI"}</label>
            <input id="ai_key" type="password" autoComplete="off" spellCheck={false} value={key}
              onChange={(e) => setKey(e.target.value)} className={box} placeholder="Dán khóa vào đây" />
          </div>
          <ErrorNote>{error}</ErrorNote>
          {note && <p role="status" className="text-sm font-medium text-done">{note}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy || !key} onClick={() => send(true)}
              className="h-12 rounded-md border-[1.5px] border-ink px-4 font-bold disabled:opacity-50">Kiểm tra khóa</button>
            <PrimaryButton type="submit" disabled={busy || !key}>{busy ? "Đang kiểm…" : "Lưu khóa"}</PrimaryButton>
          </div>
        </form>
      ) : <p className="text-sm text-ink-soft">Chỉ chủ shop được đổi khóa AI.</p>}
    </section>
  );
}
