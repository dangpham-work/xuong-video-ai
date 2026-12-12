"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Line } from "@/components/Line";
import { ScriptEditor } from "@/components/ScriptEditor";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { api, errorText, previewVoice, type JobDetail, type Recipe, type ScriptText, type ScriptView, type Station, type Voices } from "@/lib/api";
import { stationName } from "@/lib/stations";

type Outcome = "done" | "failed" | null;

const clock = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }) : "";

/** Nhật ký (Figma khung 07): trạm đã xong, mới nhất trước, kèm ghi chú của trạm. */
function JobLog({ steps, stations }: { steps: string[]; stations: Record<string, Station> }) {
  const rows = steps
    .filter((id) => stations[id]?.ended_at && stations[id].status !== "pending")
    .map((id) => ({ id, st: stations[id] }))
    .sort((a, b) => String(b.st.ended_at).localeCompare(String(a.st.ended_at)));
  if (rows.length === 0) return null;
  return (
    <section aria-label="Nhật ký" className="flex flex-col gap-2">
      <h2 className="font-bold">Nhật ký</h2>
      <ul className="flex flex-col gap-1.5 text-sm">
        {rows.map(({ id, st }) => (
          <li key={id} className="flex gap-3">
            <span className="w-12 shrink-0 text-ink-soft">{clock(st.ended_at)}</span>
            <span>
              {st.status === "failed" ? `Lỗi ở trạm ${stationName(id)}` : st.status === "skipped" ? `Bỏ qua ${stationName(id)}` : `Xong ${stationName(id)}`}
              {st.notes && st.notes.length > 0 && <span className="text-ink-soft">: {st.notes.join("; ")}</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Caption và hashtag có nút chép (Figma khung 08). */
function CaptionBox({ caption, tags }: { caption: string; tags: string[] }) {
  const [copied, setCopied] = useState(false);
  const text = `${caption}\n${tags.join(" ")}`.trim();
  return (
    <section aria-label="Caption và hashtag" className="flex flex-col gap-2 rounded-md bg-white p-4">
      <div className="flex items-center justify-between">
        <h2 className="font-bold">Caption và hashtag</h2>
        <QuietButton onClick={() => navigator.clipboard.writeText(text).then(() => setCopied(true))}>
          {copied ? "Đã chép" : "Sao chép"}
        </QuietButton>
      </div>
      <p>{caption}</p>
      <p className="text-sm text-ink-soft">{tags.join(" ")}</p>
    </section>
  );
}

export function JobView() {
  const { wid, jid } = useParams<{ wid: string; jid: string }>();
  const base = `/w/${wid}/jobs/${jid}`;
  const [steps, setSteps] = useState<string[]>([]);
  const [stations, setStations] = useState<Record<string, Station>>({});
  const [outcome, setOutcome] = useState<Outcome>(null);
  const [job, setJob] = useState<JobDetail | null>(null);
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");
  const [review, setReview] = useState<ScriptView | null>(null);
  const [editing, setEditing] = useState<ScriptView | null>(null);
  const [voices, setVoices] = useState<Voices | null>(null);
  const [newVoice, setNewVoice] = useState("");
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadJob = useCallback(() => api<JobDetail>(base).then((j) => { setJob(j); return j; }), [base]);

  useEffect(() => {
    let live = true;
    loadJob().then((j) => api<Recipe>(`/w/${wid}/recipes/${j.recipe_id}`))
      .then((r) => live && setSteps(r.steps.map((s) => s.id)))
      .catch((err) => live && setError(errorText(err)));
    return () => { live = false; };
  }, [wid, loadJob]);

  useEffect(() => {
    const es = new EventSource(`/api/app${base}/events`);
    es.onmessage = (ev) => {
      const data = JSON.parse(ev.data) as { outcome: Outcome; stations: Record<string, Station>; review?: boolean };
      setStations(data.stations);
      setOutcome(data.outcome);
      if (data.review) {
        es.close(); // chờ khách duyệt: không cần nghe tiếp tới khi bấm "Dựng video"
        api<ScriptView>(`${base}/script`).then(setReview).catch(() => setError("Không tải được kịch bản"));
        return;
      }
      if (data.outcome) {
        es.close(); // máy chủ đóng luồng khi xong; tự đóng để trình duyệt không nối lại
        void loadJob();
      }
    };
    return () => es.close();
  }, [base, round, loadJob]);

  const failedAt = Object.entries(stations).find(([, s]) => s.status === "failed")?.[0];
  useEffect(() => {
    if (failedAt !== "tts" || voices) return;
    api<Voices>(`/w/${wid}/voices`).then(setVoices).catch(() => undefined);
  }, [failedAt, voices, wid]);

  async function run(work: () => Promise<unknown>, after?: () => void) {
    setBusy(true);
    setError("");
    try {
      await work();
      after?.();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  const restart = () => { setReview(null); setEditing(null); setOutcome(null); setRound((n) => n + 1); };

  // T6.8: "Nghe cả bài" đọc lời đang sửa bằng giọng của job (không tạo job, không trừ credit).
  async function listen(script: ScriptText) {
    setError("");
    const inputs = review?.inputs ?? job?.inputs ?? {};
    const text = [script.hooks[0], ...script.body, script.cta].filter(Boolean).join(" ");
    try {
      const url = await previewVoice(wid, String(inputs.voice ?? "vieneu:Trúc Ly"), text, Number(inputs.voice_speed ?? 1) || 1);
      const audio = new Audio(url);
      await new Promise<void>((done) => { audio.onended = () => done(); audio.onerror = () => done(); audio.play().catch(() => done()); });
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(errorText(err));
    }
  }

  const approve = (script: ScriptText) => run(async () => {
    await api(`${base}/script`, { method: "PUT", body: JSON.stringify(script) });
    await api(`${base}/script/approve`, { method: "POST" });
  }, restart);

  const rewrite = () => run(() => api(`${base}/script/rewrite`, { method: "POST" }), restart);

  const resume = () => run(() => api(`${base}/resume`, {
    method: "POST", body: JSON.stringify(newVoice ? { voice: newVoice } : {}),
  }), restart);

  const cancel = () => run(() => api(`${base}/cancel`, { method: "POST" }), () => { setConfirmCancel(false); void loadJob(); });

  const openQuickEdit = () => run(() => api<ScriptView>(`${base}/script`).then(setEditing));

  const quickEdit = (script: ScriptText, price?: string) => run(() => api(`${base}/quick-edit`, {
    method: "POST", body: JSON.stringify({ script, price }),
  }), restart);

  const files = job?.data.export?.files ?? [];
  const videos = files.filter((f) => /^v\d+\.mp4$/.test(f)).sort((a, b) => parseInt(a.slice(1)) - parseInt(b.slice(1)));
  const fileUrl = (name: string) => `/api/app${base}/files/${name}`;
  const cancelled = Boolean(job?.cancelled);
  const running = !cancelled && !review && outcome === null;

  const script = job?.data.script as ScriptText | undefined;
  const covers = files.filter((f) => /^v\d+\.jpg$/.test(f));
  const subs = files.filter((f) => f.endsWith(".ass"));
  const product = String(job?.inputs?.product_name ?? "");

  const title = cancelled ? "Đã hủy, credit đã hoàn" : review ? "Duyệt kịch bản" : editing ? "Sửa nhanh"
    : outcome === "done" ? "Video đã xong" : outcome === "failed" ? "Có trạm bị lỗi" : "Đang dựng video";

  return (
    <section className="flex flex-col gap-6">
      <div>
        <Link href={`/w/${wid}`} className="text-sm text-ink-soft underline underline-offset-4">Về trang shop</Link>
        <h1 className="mt-2 text-2xl font-bold">{title}</h1>
        {running && <p className="mt-1 text-ink-soft">Bạn có thể đóng trang này. Xưởng vẫn làm tiếp và gửi email khi video xong.</p>}
      </div>
      {!review && !editing && <ErrorNote>{error}</ErrorNote>}

      {review && (
        <>
          <p className="-mt-4 text-ink-soft">
            Sửa câu nào cũng được. Bấm “Dựng video” thì xưởng đọc giọng và dựng đúng lời này. Credit chỉ trừ khi video làm xong.
          </p>
          <ScriptEditor key={JSON.stringify(review.script)} view={review} busy={busy} error={error} submitLabel="Dựng video"
            onSubmit={approve} onListen={listen}
            extra={review.rewrites_left > 0 && (
              <button type="button" onClick={rewrite} disabled={busy}
                className="h-12 rounded-md border-[1.5px] border-ink px-5 font-bold disabled:opacity-50">
                Viết lại cả kịch bản (còn {review.rewrites_left} lần)
              </button>
            )} />
        </>
      )}

      {editing && (
        <>
          <p className="-mt-4 text-ink-soft">
            Đổi câu mở đầu, giá hoặc lời rồi dựng lại, không phải làm từ đầu và không tốn thêm credit.
            Video cũ được thay bằng bản mới. Còn {editing.quick_edits_left ?? 0} lần sửa nhanh.
          </p>
          <ScriptEditor view={editing} busy={busy} error={error} submitLabel="Dựng lại video"
            price={String(editing.inputs.price ?? "")} onSubmit={quickEdit}
            extra={<QuietButton type="button" onClick={() => setEditing(null)}>Thôi, giữ video cũ</QuietButton>} />
        </>
      )}

      {!editing && outcome === "done" && videos.length > 0 && (
        <>
          <p className="-mt-4 text-ink-soft">
            {product && `${product}. `}{job?.expires_at && `Lưu đến ${new Date(job.expires_at).toLocaleDateString("vi-VN")}, tải về trước ngày này.`}
          </p>
          <div className="flex flex-wrap gap-2">
            <a href={`/api/app${base}/archive`} download
              className="flex h-12 flex-1 items-center justify-center rounded-md bg-tape px-5 font-bold text-ink active:bg-tape-deep">
              Tải cả {videos.length} video
            </a>
            {job && (
              <Link href={`/w/${wid}/tao/${job.recipe_id}?tu-job=${jid}`}
                className="flex h-12 flex-1 items-center justify-center rounded-md border-[1.5px] border-ink px-5 font-bold">
                Tạo bản mới từ video này
              </Link>
            )}
          </div>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {videos.map((v, i) => (
              <li key={v} className="flex flex-col gap-2">
                <video controls playsInline preload="metadata" src={fileUrl(v)}
                  poster={files.includes(v.replace(".mp4", ".jpg")) ? fileUrl(v.replace(".mp4", ".jpg")) : undefined}
                  className="aspect-[9/16] w-full rounded-md bg-ink object-cover" />
                <a href={fileUrl(v)} download={v}
                  className="flex h-10 items-center justify-center rounded-md border-[1.5px] border-ink text-sm font-bold">
                  Tải phiên bản {i + 1}
                </a>
              </li>
            ))}
          </ul>
          {script?.caption && <CaptionBox caption={script.caption} tags={script.hashtags ?? []} />}
          <section aria-label="File kèm theo" className="flex flex-col gap-2">
            <h2 className="font-bold">File kèm theo</h2>
            <ul className="flex flex-col gap-1 text-sm">
              {covers.length > 0 && <li>Ảnh bìa: {covers.map((f) => <a key={f} href={fileUrl(f)} download={f} className="mr-3 underline">{f}</a>)}</li>}
              {subs.length > 0 && <li>Phụ đề ASS: {subs.map((f) => <a key={f} href={fileUrl(f)} download={f} className="mr-3 underline">{f}</a>)}</li>}
              {files.includes("bao_cao.md") && <li>Báo cáo từ khóa, thời lượng: <a href={fileUrl("bao_cao.md")} download className="underline">bao_cao.md</a></li>}
            </ul>
          </section>
          {"script" in (job?.data ?? {}) && (
            <div className="flex flex-col gap-2 rounded-md bg-white p-4">
              <h2 className="font-bold">Cần sửa nhỏ?</h2>
              <p className="text-sm text-ink-soft">Đổi câu mở đầu, giá hoặc phụ đề mà không phải làm lại từ đầu.</p>
              <PrimaryButton onClick={openQuickEdit} disabled={busy}>Mở trình sửa nhanh</PrimaryButton>
            </div>
          )}
        </>
      )}

      {running && (
        confirmCancel ? (
          <div className="flex flex-col gap-2 rounded-md bg-white p-4">
            <p className="text-sm">Hủy video này? Xưởng dừng ở trạm đang chạy và hoàn lại toàn bộ credit đang giữ.</p>
            <PrimaryButton onClick={cancel} disabled={busy}>Hủy và hoàn credit</PrimaryButton>
            <QuietButton onClick={() => setConfirmCancel(false)}>Làm tiếp</QuietButton>
          </div>
        ) : <QuietButton onClick={() => setConfirmCancel(true)}>Hủy và hoàn credit</QuietButton>
      )}

      {outcome === "failed" && !cancelled && (
        <div className="flex flex-col gap-2 rounded-md bg-white p-4">
          {failedAt && <p className="font-bold">Trạm {stationName(failedAt)} chưa xong: {stations[failedAt]?.error}</p>}
          <p className="text-sm text-ink-soft">
            Credit của video này đang được giữ. Chạy tiếp từ trạm lỗi không tính thêm credit; hủy thì hoàn lại toàn bộ.
            Không chạy tiếp trong 24 giờ thì xưởng tự hủy và hoàn credit.
          </p>
          {failedAt === "tts" && voices && (
            <div className="flex flex-col gap-1.5">
              <label htmlFor="new-voice" className="text-sm font-medium">Đổi giọng khác (không bắt buộc)</label>
              <select id="new-voice" value={newVoice} onChange={(e) => setNewVoice(e.target.value)}
                className="h-12 rounded-md border-[1.5px] border-line bg-white px-3">
                <option value="">Giữ giọng cũ</option>
                {[...voices.own, ...voices.builtin].map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
              </select>
            </div>
          )}
          <PrimaryButton onClick={resume} disabled={busy}>Chạy tiếp từ trạm lỗi</PrimaryButton>
          <QuietButton onClick={cancel} disabled={busy}>Hủy và hoàn credit</QuietButton>
        </div>
      )}

      {!review && !editing && steps.length > 0 && <Line steps={steps} stations={stations} />}
      {!review && !editing && <JobLog steps={steps} stations={stations} />}
    </section>
  );
}
