"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { PlanNotice } from "@/components/PlanNotice";
import { useSession } from "@/components/Session";
import { api, type JobRow } from "@/lib/api";
import { jobStatusText } from "@/lib/stations";

const when = (iso: string) =>
  new Date(iso).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });

export function WorkspaceHome() {
  const { me } = useSession();
  const { wid } = useParams<{ wid: string }>();
  const [jobs, setJobs] = useState<JobRow[] | null>(null);
  const ws = me.workspaces.find((w) => w.id === wid);

  useEffect(() => {
    let live = true;
    api<{ jobs: JobRow[] }>(`/w/${wid}/jobs`).then((r) => live && setJobs(r.jobs)).catch(() => live && setJobs([]));
    return () => { live = false; };
  }, [wid]);

  if (!ws) return <p className="text-ink-soft">Không tìm thấy shop này trong tài khoản của bạn.</p>;
  return (
    <section className="flex flex-col gap-6">
      <div className="flex items-end justify-between gap-4">
        <h1 className="text-2xl font-bold leading-tight">{ws.name}</h1>
        <p className="shrink-0 text-right text-ink-soft">
          <span className="font-bold text-ink">{ws.balance.toLocaleString("vi-VN")}</span> credit
          <br />
          <Link href={`/w/${wid}/vi`} className="text-sm font-medium text-ink underline underline-offset-4">{ws.plan_active ? "Nạp thêm credit" : "Xem gói"}</Link>
        </p>
      </div>
      <PlanNotice ws={ws} />
      <Link href={`/w/${wid}/tao`}
        className="flex h-12 items-center justify-center rounded-md bg-tape px-5 font-bold text-ink active:bg-tape-deep">
        Tạo video
      </Link>
      <div className="flex flex-wrap gap-x-5 gap-y-2">
        <Link href={`/w/${wid}/giong`} className="text-sm font-medium underline underline-offset-4">Giọng riêng của shop</Link>
        <Link href={`/w/${wid}/api`} className="text-sm font-medium underline underline-offset-4">Khóa API cho nhà phát triển</Link>
      </div>
      {jobs && jobs.length === 0 && (
        <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
          Chưa có video nào. Tạo video đầu tiên từ clip sản phẩm của bạn.
        </p>
      )}
      {jobs && jobs.length > 0 && (
        <ul aria-label="Video đã tạo" className="divide-y divide-line border-y border-line">
          {jobs.map((j) => (
            <li key={j.id}>
              <Link href={`/w/${wid}/jobs/${j.id}`} className="flex items-center justify-between gap-3 py-3">
                <span className="text-sm text-ink-soft">{when(j.created_at)}</span>
                <span className={`text-sm font-medium ${j.status === "failed" ? "text-fail" : j.status === "done" ? "text-done" : ""}`}>
                  {jobStatusText(j.status)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
