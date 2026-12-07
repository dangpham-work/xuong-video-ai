"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { Line } from "@/components/Line";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, type JobDetail, type Recipe, type Station } from "@/lib/api";

type Outcome = "done" | "failed" | null;

export function JobView() {
  const { wid, jid } = useParams<{ wid: string; jid: string }>();
  const base = `/w/${wid}/jobs/${jid}`;
  const [steps, setSteps] = useState<string[]>([]);
  const [stations, setStations] = useState<Record<string, Station>>({});
  const [outcome, setOutcome] = useState<Outcome>(null);
  const [job, setJob] = useState<JobDetail | null>(null);
  const [round, setRound] = useState(0);
  const [error, setError] = useState("");

  const loadJob = useCallback(() => api<JobDetail>(base).then((j) => { setJob(j); return j; }), [base]);

  useEffect(() => {
    let live = true;
    loadJob().then((j) => api<Recipe>(`/w/${wid}/recipes/${j.recipe_id}`))
      .then((r) => live && setSteps(r.steps.map((s) => s.id)))
      .catch((err) => live && setError(err instanceof ApiError ? err.message : "Không tải được video này"));
    return () => { live = false; };
  }, [wid, loadJob]);

  useEffect(() => {
    const es = new EventSource(`/api/app${base}/events`);
    es.onmessage = (ev) => {
      const data = JSON.parse(ev.data) as { outcome: Outcome; stations: Record<string, Station> };
      setStations(data.stations);
      setOutcome(data.outcome);
      if (data.outcome) {
        es.close(); // máy chủ đóng luồng khi xong; tự đóng để trình duyệt không nối lại
        void loadJob();
      }
    };
    return () => es.close();
  }, [base, round, loadJob]);

  async function act(path: "resume" | "cancel") {
    setError("");
    try {
      await api(`${base}/${path}`, { method: "POST" });
      if (path === "resume") { setOutcome(null); setRound((n) => n + 1); }
      else await loadJob();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
    }
  }

  const files = job?.data.export?.files ?? [];
  const videos = files.filter((f) => /^v\d+\.mp4$/.test(f)).sort((a, b) => parseInt(a.slice(1)) - parseInt(b.slice(1)));
  const fileUrl = (name: string) => `/api/app${base}/files/${name}`;
  const cancelled = job?.status === "cancelled";

  return (
    <section className="flex flex-col gap-6">
      <div>
        <Link href={`/w/${wid}`} className="text-sm text-ink-soft underline underline-offset-4">Về trang shop</Link>
        <h1 className="mt-2 text-2xl font-bold">
          {cancelled ? "Đã hủy, credit đã hoàn" : outcome === "done" ? "Video đã xong" : outcome === "failed" ? "Có trạm bị lỗi" : "Đang làm video"}
        </h1>
      </div>
      <ErrorNote>{error}</ErrorNote>
      {outcome === "done" && videos.length > 0 && (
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
      )}
      {outcome === "failed" && !cancelled && (
        <div className="flex flex-col gap-2 rounded-md bg-white p-4">
          <p className="text-sm text-ink-soft">
            Credit của video này đang được giữ. Chạy tiếp từ trạm lỗi không tính thêm credit; hủy thì hoàn lại toàn bộ.
          </p>
          <PrimaryButton onClick={() => act("resume")}>Chạy tiếp từ trạm lỗi</PrimaryButton>
          <QuietButton onClick={() => act("cancel")}>Hủy và hoàn credit</QuietButton>
        </div>
      )}
      {steps.length > 0 && <Line steps={steps} stations={stations} />}
    </section>
  );
}
