"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, errorText, previewVoice, type ShopProfile, type VoiceOption, type Voices } from "@/lib/api";

type Filter = "all" | "bac" | "trung" | "nam" | "nu" | "nam_gioi";
const FILTERS: [Filter, string][] = [["all", "Tất cả"], ["bac", "Miền Bắc"], ["trung", "Miền Trung"], ["nam", "Miền Nam"], ["nu", "Nữ"], ["nam_gioi", "Nam"]];
const REGION = { bac: "miền Bắc", trung: "miền Trung", nam: "miền Nam" } as const;

const describe = (v: VoiceOption) =>
  [v.gender === "nu" ? "Nữ" : v.gender === "nam" ? "Nam" : null, v.region ? REGION[v.region] : null].filter(Boolean).join(", ");

function matches(v: VoiceOption, f: Filter) {
  if (f === "all") return true;
  if (f === "nu") return v.gender === "nu";
  if (f === "nam_gioi") return v.gender === "nam";
  return v.region === f;
}

/** Thu âm ngay trên web (MediaRecorder). Trình duyệt không hỗ trợ thì chỉ còn ô tải file. */
function Recorder({ onDone }: { onDone: (file: File) => void }) {
  const [state, setState] = useState<"idle" | "recording" | "done" | "denied">("idle");
  const [seconds, setSeconds] = useState(0);
  const rec = useRef<MediaRecorder | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const supported = typeof window !== "undefined" && "MediaRecorder" in window && !!navigator.mediaDevices;
  if (!supported) return null;

  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const r = new MediaRecorder(stream);
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = r.mimeType || "audio/webm";
        onDone(new File(chunks, `thu-am.${type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : "webm"}`, { type }));
        setState("done");
      };
      rec.current = r;
      r.start();
      setSeconds(0);
      timer.current = setInterval(() => setSeconds((s) => {
        if (s + 1 >= 10) stop(); // tối đa 10 giây (máy chỉ lấy 3–8 giây đầu)
        return s + 1;
      }), 1000);
      setState("recording");
    } catch {
      setState("denied");
    }
  }

  function stop() {
    if (timer.current) clearInterval(timer.current);
    if (rec.current?.state === "recording") rec.current.stop();
  }

  return (
    <div className="flex flex-col gap-1.5">
      {state === "recording" ? (
        <button type="button" onClick={stop} className="h-12 rounded-md bg-fail px-5 font-bold text-white">Dừng thu ({seconds} giây)</button>
      ) : (
        <button type="button" onClick={start} className="h-12 rounded-md border-[1.5px] border-ink px-5 font-bold">
          {state === "done" ? "Thu lại" : "Bấm để thu âm"}
        </button>
      )}
      {state === "done" && <p role="status" className="text-sm text-done">Đã thu xong, bấm “Thêm giọng” để gửi.</p>}
      {state === "denied" && <p className="text-sm text-fail">Trình duyệt chưa cho dùng micro. Hãy cho phép, hoặc tải file lên.</p>}
    </div>
  );
}

export function VoiceList() {
  const { wid } = useParams<{ wid: string }>();
  const [voices, setVoices] = useState<Voices | null>(null);
  const [shop, setShop] = useState<ShopProfile | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [sample, setSample] = useState("");
  const [editingSample, setEditingSample] = useState(false);
  const [playing, setPlaying] = useState("");
  const [recorded, setRecorded] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState("");
  const audio = useRef<HTMLAudioElement | null>(null);

  const load = useCallback(() => Promise.all([api<Voices>(`/w/${wid}/voices`), api<ShopProfile>(`/w/${wid}/shop`).catch(() => null)])
    .then(([v, s]) => { setVoices(v); setShop(s); setSample((cur) => cur || v.sample_text || ""); }), [wid]);
  useEffect(() => { load().catch(() => setError("Không tải được danh sách giọng")); }, [load]);

  async function listen(v: VoiceOption) {
    setError("");
    setPlaying(v.value);
    try {
      const url = await previewVoice(wid, v.value, sample);
      audio.current?.pause();
      audio.current = new Audio(url);
      audio.current.onended = () => { URL.revokeObjectURL(url); setPlaying(""); };
      await audio.current.play().catch(() => setPlaying(""));
    } catch (err) {
      setError(errorText(err));
      setPlaying("");
    }
  }

  async function chooseVoice(value: string) {
    setError("");
    try {
      setShop(await api<ShopProfile>(`/w/${wid}/shop/default-voice`, { method: "PUT", body: JSON.stringify({ voice: value }) }));
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = new FormData(form);
    body.set("consent", body.get("consent") === "on" ? "true" : "false");
    const picked = body.get("file");
    if (recorded && (!(picked instanceof File) || picked.size === 0)) body.set("file", recorded);
    setBusy(true);
    setError("");
    try {
      await api(`/w/${wid}/voices`, { method: "POST", body });
      form.reset();
      setRecorded(null);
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
  const current = shop?.default_voice ?? "vieneu:Trúc Ly";
  const row = (v: VoiceOption, own?: { id: string }) => (
    <li key={v.value} className="flex flex-wrap items-center gap-2 py-3">
      <span className="min-w-0 flex-1">
        <span className="block truncate font-medium">{v.name}</span>
        <span className="block text-sm text-ink-soft">{own ? "Giọng riêng, video luôn có nhãn AI" : describe(v) || "Chưa ghi miền"}</span>
      </span>
      <QuietButton aria-label={`Nghe thử ${v.name}`} onClick={() => listen(v)} disabled={playing !== "" || !sample.trim()}>
        {playing === v.value ? "Đang đọc…" : "Nghe thử"}
      </QuietButton>
      {current === v.value ? <span className="px-3 text-sm font-bold text-done">Đang dùng</span>
        : <QuietButton aria-label={`Dùng giọng ${v.name}`} onClick={() => chooseVoice(v.value)}>Dùng giọng này</QuietButton>}
      {own && (confirming === own.id ? (
        <span className="flex shrink-0">
          <QuietButton onClick={() => remove(own.id)}>Xóa hẳn</QuietButton>
          <QuietButton onClick={() => setConfirming("")}>Giữ lại</QuietButton>
        </span>
      ) : <QuietButton aria-label={`Xóa giọng ${v.name}`} onClick={() => setConfirming(own.id)}>Xóa</QuietButton>)}
    </li>
  );

  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold leading-tight">Giọng đọc</h1>
        <p className="mt-1 text-ink-soft">Chọn giọng mặc định cho shop, hoặc tạo giọng của riêng bạn.</p>
      </div>
      <div role="group" aria-label="Lọc giọng" className="-mx-4 flex gap-2 overflow-x-auto px-4">
        {FILTERS.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={filter === key} onClick={() => setFilter(key)}
            className={`h-9 shrink-0 rounded-full border-[1.5px] px-3 text-sm font-medium ${filter === key ? "border-ink bg-ink text-paper" : "border-line bg-white"}`}>
            {label}
          </button>
        ))}
      </div>
      <div className="flex flex-col gap-1.5 rounded-md bg-white p-4">
        <div className="flex items-center justify-between">
          <label htmlFor="sample" className="text-sm font-medium">Câu nghe thử</label>
          <QuietButton onClick={() => setEditingSample(!editingSample)}>{editingSample ? "Xong" : "Sửa câu"}</QuietButton>
        </div>
        {editingSample
          ? <textarea id="sample" rows={2} maxLength={600} value={sample} onChange={(e) => setSample(e.target.value.normalize("NFC"))}
              className="rounded-md border-[1.5px] border-line px-3 py-2 outline-none focus:border-ink" />
          : <p id="sample" className="text-lg font-bold">{sample}</p>}
      </div>
      <ErrorNote>{error}</ErrorNote>
      {voices.own.length > 0 && (
        <section className="flex flex-col">
          <h2 className="font-bold">Giọng riêng của shop</h2>
          <ul aria-label="Giọng riêng" className="divide-y divide-line border-y border-line">{voices.own.map((v) => row(v, v))}</ul>
        </section>
      )}
      <section className="flex flex-col">
        <h2 className="font-bold">Giọng có sẵn</h2>
        <ul aria-label="Giọng có sẵn" className="divide-y divide-line border-y border-line">
          {voices.builtin.filter((v) => matches(v, filter)).map((v) => row(v))}
        </ul>
        {voices.builtin.filter((v) => matches(v, filter)).length === 0 && (
          <p className="py-4 text-sm text-ink-soft">Chưa có giọng nào thuộc nhóm này.</p>
        )}
      </section>
      <form onSubmit={add} className="flex flex-col gap-4">
        <h2 className="font-bold">Tạo giọng của riêng bạn</h2>
        <div className="rounded-md bg-white p-4">
          <p className="text-sm text-ink-soft">Người có giọng tự đọc to câu này, ở nơi yên tĩnh, trong 3 đến 8 giây:</p>
          <p className="mt-2 text-lg font-bold">{voices.consent_text}</p>
        </div>
        <Field label="Tên giọng" name="name" required maxLength={60} />
        <Recorder onDone={setRecorded} />
        <Field label="File ghi âm" name="file" type="file" accept="audio/*" required={!recorded} style={{ paddingTop: 10 }}
          hint="Hoặc tải lên file MP3, WAV" />
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" name="consent" required className="mt-0.5 size-5 shrink-0 accent-ink" />
          Đây là giọng của tôi, hoặc của người đã đồng ý cho shop dùng giọng này.
        </label>
        <ErrorNote>{error}</ErrorNote>
        <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang kiểm tra đoạn ghi âm…" : "Thêm giọng"}</PrimaryButton>
        <p className="text-sm text-ink-soft">Video dùng giọng nhân bản luôn có nhãn “Video có sử dụng AI”.</p>
      </form>
    </section>
  );
}
