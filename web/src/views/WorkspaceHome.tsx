"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";

import { PlanNotice } from "@/components/PlanNotice";
import { useSession } from "@/components/Session";
import { VideoCard } from "@/components/VideoCard";
import { api, type JobList, type SetupStatus } from "@/lib/api";
import { setPendingFiles } from "@/lib/pending";
import { jobStatusText, stationName } from "@/lib/stations";

const SALES = "ban_hang_tu_clip"; // thả clip ở trang chủ thì mở công thức này (Figma khung 03)
const ACTIVE = new Set(["queued", "running"]);
const hideKey = (wid: string) => `xvai-an-thiet-lap-${wid}`;

/** T4.6: nhắc thiết lập shop khi còn bước chưa xong; "Để sau" ẩn trên máy này. */
function SetupCard({ wid }: { wid: string }) {
  const [status, setStatus] = useState<SetupStatus | null>(null);
  useEffect(() => {
    let live = true;
    api<SetupStatus>(`/w/${wid}/setup`)
      .then((st) => live && setStatus(window.localStorage.getItem(hideKey(wid)) ? null : st))
      .catch(() => null);
    return () => { live = false; };
  }, [wid]);
  if (!status || status.done) return null;
  const done = status.steps.filter((s) => s.done).length;
  return (
    <section aria-label="Thiết lập shop" className="flex flex-wrap items-center justify-between gap-3 rounded-md border-l-4 border-tape bg-white p-3">
      <span className="min-w-0 text-sm">
        <span className="font-medium">Thiết lập shop: xong {done}/{status.steps.length} bước</span>
        <br /><span className="text-ink-soft">Điền thông tin shop, sản phẩm, giọng đọc một lần để video sau tự dùng.</span>
      </span>
      <span className="flex shrink-0 items-center gap-1">
        <button type="button" className="h-10 px-2 text-sm text-ink-soft underline-offset-4 hover:underline"
          onClick={() => { window.localStorage.setItem(hideKey(wid), "1"); setStatus(null); }}>Để sau</button>
        <Link href={`/w/${wid}/thiet-lap`} className="text-sm font-bold underline underline-offset-4">Tiếp tục thiết lập</Link>
      </span>
    </section>
  );
}

export function WorkspaceHome() {
  const { me } = useSession();
  const { wid } = useParams<{ wid: string }>();
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [list, setList] = useState<JobList | null>(null);
  const [dragging, setDragging] = useState(false);
  const ws = me.workspaces.find((w) => w.id === wid);

  useEffect(() => {
    let live = true;
    const load = () => api<JobList>(`/w/${wid}/jobs?limit=60`).then((r) => live && setList(r))
      .catch(() => live && setList({ jobs: [], keep_days: 7 }));
    void load();
    const t = setInterval(load, 10_000); // "Đang làm" tự cập nhật trạm
    return () => { live = false; clearInterval(t); };
  }, [wid]);

  function startWith(files: File[]) {
    const ok = files.filter((f) => /^(video|image)\//.test(f.type)).slice(0, 15);
    if (ok.length === 0) return;
    setPendingFiles(ok);
    router.push(`/w/${wid}/tao/${SALES}?tu=trang-chu`);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    startWith(Array.from(e.dataTransfer.files));
  }

  function onLink(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const link = String(new FormData(e.currentTarget).get("link") ?? "").trim();
    if (link) router.push(`/w/${wid}/tao/${SALES}?link=${encodeURIComponent(link)}`);
  }

  if (!ws) return <p className="text-ink-soft">Không tìm thấy shop này trong tài khoản của bạn.</p>;
  const jobs = list?.jobs ?? [];
  const active = jobs.filter((j) => ACTIVE.has(j.status));
  const reviews = jobs.filter((j) => j.status === "review");
  const failed = jobs.filter((j) => j.status === "failed");
  const expiring = jobs.filter((j) => j.status === "done" && j.videos > 0 && j.days_left <= 3);
  const recent = jobs.filter((j) => j.status === "done" && j.videos > 0).slice(0, 6);
  const attention = reviews.length + failed.length + (expiring.length ? 1 : 0);

  return (
    <section className="flex flex-col gap-6">
      <div className="flex items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate text-sm font-medium text-ink-soft">{ws.name}</h1>
          <h2 className="text-2xl font-bold leading-tight">Hôm nay làm video gì?</h2>
        </div>
        <p className="shrink-0 text-right text-ink-soft">
          <span className="font-bold text-ink">{ws.balance.toLocaleString("vi-VN")}</span> credit
          <br />
          <Link href={`/w/${wid}/vi`} className="text-sm font-medium text-ink underline underline-offset-4">{ws.plan_active ? "Nạp thêm credit" : "Xem gói"}</Link>
        </p>
      </div>
      <PlanNotice ws={ws} />
      {ws.role !== "viewer" && <SetupCard wid={wid} />}

      <div onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}
        className={`flex flex-col items-center gap-3 rounded-md border-2 border-dashed px-4 py-8 text-center ${dragging ? "border-ink bg-tape-wash" : "border-line bg-white"}`}>
        <p className="font-bold">Thả clip hoặc ảnh sản phẩm vào đây</p>
        <p className="text-sm text-ink-soft">MP4, MOV, JPG, PNG. Tối đa 15 file cho một video.</p>
        <input ref={fileRef} type="file" multiple accept="video/*,image/*" aria-label="Chọn clip từ máy" className="hidden"
          onChange={(e) => startWith(Array.from(e.target.files ?? []))} />
        <button type="button" onClick={() => fileRef.current?.click()}
          className="h-11 rounded-md bg-tape px-5 font-bold text-ink active:bg-tape-deep">Chọn từ máy</button>
        <form onSubmit={onLink} className="flex w-full max-w-md gap-2">
          <label htmlFor="home-link" className="sr-only">Dán link video của bạn</label>
          <input id="home-link" name="link" type="url" placeholder="Dán link video của bạn"
            className="h-11 min-w-0 flex-1 rounded-md border-[1.5px] border-line bg-white px-3 outline-none focus:border-ink" />
          <button type="submit" className="h-11 shrink-0 rounded-md border-[1.5px] border-ink px-4 text-sm font-bold">Dùng link</button>
        </form>
        <Link href={`/w/${wid}/tao`} className="text-sm font-medium underline underline-offset-4">Hoặc chọn loại video khác</Link>
      </div>

      {attention > 0 && (
        <section aria-label="Cần bạn xem" className="flex flex-col gap-2">
          <h2 className="font-bold">Cần bạn xem</h2>
          <ul className="flex flex-col gap-2">
            {reviews.map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-3 rounded-md bg-white p-3">
                <span className="min-w-0 text-sm"><span className="font-medium">Duyệt kịch bản “{j.title}”</span></span>
                <Link href={`/w/${wid}/jobs/${j.id}`} className="shrink-0 text-sm font-bold underline underline-offset-4">Mở kịch bản</Link>
              </li>
            ))}
            {failed.map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-3 rounded-md bg-white p-3">
                <span className="min-w-0 text-sm">
                  <span className="font-medium">“{j.title}” dừng ở trạm {stationName(j.progress.current ?? "")}</span>
                  <br /><span className="text-ink-soft">Chạy tiếp không tốn thêm credit.</span>
                </span>
                <Link href={`/w/${wid}/jobs/${j.id}`} className="shrink-0 text-sm font-bold underline underline-offset-4">Chạy tiếp</Link>
              </li>
            ))}
            {expiring.length > 0 && (
              <li className="flex items-center justify-between gap-3 rounded-md bg-white p-3">
                <span className="min-w-0 text-sm">
                  <span className="font-medium">{expiring.length} video sắp hết hạn lưu</span>
                  <br /><span className="text-ink-soft">Tải về trước khi xưởng xóa file.</span>
                </span>
                <Link href={`/w/${wid}/thu-vien?het-han=1`} className="shrink-0 text-sm font-bold underline underline-offset-4">Xem {expiring.length} video</Link>
              </li>
            )}
          </ul>
        </section>
      )}

      {active.length > 0 && (
        <section aria-label="Đang làm" className="flex flex-col gap-2">
          <h2 className="font-bold">Đang làm</h2>
          <ul className="divide-y divide-line border-y border-line">
            {active.map((j) => (
              <li key={j.id}>
                <Link href={`/w/${wid}/jobs/${j.id}`} className="flex items-center justify-between gap-3 py-3">
                  <span className="min-w-0">
                    <span className="block truncate font-medium">{j.title}</span>
                    <span className="block text-sm text-ink-soft">{j.recipe_title}</span>
                  </span>
                  <span className="shrink-0 text-right text-sm">
                    {j.status === "queued" && j.progress.done === 0 ? jobStatusText("queued")
                      : <>{stationName(j.progress.current ?? "")}<br /><span className="text-ink-soft">Trạm {j.progress.done + 1} / {j.progress.total}</span></>}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-label="Video mới xong" className="flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <h2 className="font-bold">Video mới xong</h2>
          <Link href={`/w/${wid}/thu-vien`} className="text-sm font-medium underline underline-offset-4">Mở thư viện</Link>
        </div>
        {list && recent.length === 0 && (
          <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
            Chưa có video nào. Tạo video đầu tiên từ clip sản phẩm của bạn.
          </p>
        )}
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {recent.map((j) => <li key={j.id}><VideoCard wid={wid} job={j} /></li>)}
        </ul>
      </section>
    </section>
  );
}
