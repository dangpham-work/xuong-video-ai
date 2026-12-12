import Link from "next/link";

import type { JobRow } from "@/lib/api";

const when = (iso: string) =>
  new Date(iso).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });

/** Thẻ video 9:16 có ảnh bìa (Figma khung 03, 09). Chọn nhiều thì hiện ô đánh dấu thay cho link. */
export function VideoCard({ wid, job, selectable, selected, onToggle }: {
  wid: string; job: JobRow; selectable?: boolean; selected?: boolean; onToggle?: () => void;
}) {
  const poster = job.poster ? `/api/app/w/${wid}/jobs/${job.id}/files/${job.poster}` : null;
  const body = (
    <>
      <span className="relative block aspect-[9/16] overflow-hidden rounded-md bg-ink">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {poster && <img src={poster} alt="" className="size-full object-cover" />}
        {job.price && <span className="absolute bottom-2 left-2 rounded bg-tape px-1.5 py-0.5 text-xs font-bold text-ink">{job.price}</span>}
        {job.videos > 1 && <span className="absolute right-2 top-2 rounded bg-ink/80 px-1.5 py-0.5 text-xs text-paper">{job.videos} bản</span>}
        {selectable && (
          <span aria-hidden className={`absolute left-2 top-2 flex size-6 items-center justify-center rounded border-2 border-white ${selected ? "bg-tape text-ink" : "bg-ink/40"}`}>
            {selected ? "✓" : ""}
          </span>
        )}
      </span>
      <span className="mt-1.5 block truncate text-sm font-medium">{job.title}</span>
      <span className={`block text-xs ${job.days_left <= 3 ? "font-bold text-fail" : "text-ink-soft"}`}>
        {job.status === "done" ? `Còn ${job.days_left} ngày` : when(job.created_at)}
      </span>
    </>
  );
  if (selectable) {
    return (
      <button type="button" role="checkbox" aria-checked={selected} aria-label={job.title} onClick={onToggle} className="text-left">
        {body}
      </button>
    );
  }
  return <Link href={`/w/${wid}/jobs/${job.id}`} className="block">{body}</Link>;
}
