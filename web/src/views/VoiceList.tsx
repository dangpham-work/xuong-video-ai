"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, type Voices } from "@/lib/api";

export function VoiceList() {
  const { wid } = useParams<{ wid: string }>();
  const [voices, setVoices] = useState<Voices | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState("");

  const load = useCallback(() => api<Voices>(`/w/${wid}/voices`).then(setVoices), [wid]);
  useEffect(() => { load().catch(() => setError("Không tải được danh sách giọng")); }, [load]);

  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = new FormData(form);
    body.set("consent", body.get("consent") === "on" ? "true" : "false");
    setBusy(true);
    setError("");
    try {
      await api(`/w/${wid}/voices`, { method: "POST", body });
      form.reset();
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setConfirming("");
    setError("");
    try {
      await api(`/w/${wid}/voices/${id}`, { method: "DELETE" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không xóa được giọng");
    }
  }

  if (!voices) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold leading-tight">Giọng riêng của shop</h1>
        <p className="mt-1 text-ink-soft">Ghi âm một câu, rồi chọn giọng đó khi tạo video. Video dùng giọng riêng luôn có nhãn AI.</p>
      </div>
      {voices.own.length > 0 && (
        <ul aria-label="Giọng riêng" className="divide-y divide-line border-y border-line">
          {voices.own.map((v) => (
            <li key={v.id} className="flex items-center justify-between gap-3 py-2">
              <span className="min-w-0 truncate font-medium">{v.name}</span>
              {confirming === v.id ? (
                <span className="flex shrink-0">
                  <QuietButton onClick={() => remove(v.id)}>Xóa hẳn</QuietButton>
                  <QuietButton onClick={() => setConfirming("")}>Giữ lại</QuietButton>
                </span>
              ) : <QuietButton aria-label={`Xóa giọng ${v.name}`} onClick={() => setConfirming(v.id)}>Xóa</QuietButton>}
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={add} className="flex flex-col gap-4">
        <h2 className="font-bold">Thêm giọng</h2>
        <div className="rounded-md bg-white p-4">
          <p className="text-sm text-ink-soft">Người có giọng tự đọc câu này, ở nơi yên tĩnh, trong 3 đến 8 giây:</p>
          <p className="mt-2 text-lg font-bold">{voices.consent_text}</p>
        </div>
        <Field label="Tên giọng" name="name" required maxLength={60} />
        <Field label="File ghi âm" name="file" type="file" accept="audio/*" required style={{ paddingTop: 10 }} />
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" name="consent" required className="mt-0.5 size-5 shrink-0 accent-ink" />
          Đây là giọng của tôi, hoặc của người đã đồng ý cho shop dùng giọng này.
        </label>
        <ErrorNote>{error}</ErrorNote>
        <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang kiểm tra đoạn ghi âm…" : "Thêm giọng"}</PrimaryButton>
      </form>
    </section>
  );
}
