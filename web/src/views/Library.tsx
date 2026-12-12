"use client";

import { useParams, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { VideoCard } from "@/components/VideoCard";
import { api, errorText, type JobList, type RecipeSummary } from "@/lib/api";

const chip = (on: boolean) =>
  `h-9 shrink-0 rounded-full border-[1.5px] px-3 text-sm font-medium ${on ? "border-ink bg-ink text-paper" : "border-line bg-white"}`;

/** Thư viện video (Figma khung 09): tìm theo tên sản phẩm, lọc loại, sắp hết hạn, chọn nhiều để tải hoặc xóa. */
export function Library() {
  const { wid } = useParams<{ wid: string }>();
  const params = useSearchParams();
  const [list, setList] = useState<JobList | null>(null);
  const [recipes, setRecipes] = useState<RecipeSummary[]>([]);
  const [q, setQ] = useState("");
  const [recipe, setRecipe] = useState("");
  const [expiring, setExpiring] = useState(params.get("het-han") === "1");
  const [picking, setPicking] = useState(false);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    const qs = new URLSearchParams({ q: q.normalize("NFC").trim(), recipe, ...(expiring ? { expiring: "1" } : {}) });
    return api<JobList>(`/w/${wid}/jobs?${qs}`).then(setList).catch((err) => setError(errorText(err)));
  }, [wid, q, recipe, expiring]);

  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);
  useEffect(() => {
    api<{ recipes: RecipeSummary[] }>(`/w/${wid}/recipes`).then((r) => setRecipes(r.recipes)).catch(() => undefined);
  }, [wid]);

  const done = (list?.jobs ?? []).filter((j) => j.status === "done" && j.videos > 0);
  const shown = picking ? done : list?.jobs ?? [];
  const toggle = (id: string) => setPicked((cur) => {
    const next = new Set(cur);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });

  function downloadPicked() {
    // Mỗi video một file zip gồm mọi phiên bản (T6.5). Trình duyệt tự hỏi khi tải nhiều file.
    for (const id of picked) {
      const a = document.createElement("a");
      a.href = `/api/app/w/${wid}/jobs/${id}/archive`;
      a.download = "";
      document.body.append(a);
      a.click();
      a.remove();
    }
  }

  async function deletePicked() {
    setError("");
    try {
      for (const id of picked) await api(`/w/${wid}/jobs/${id}`, { method: "DELETE" });
      setPicked(new Set());
      setPicking(false);
      setConfirmDelete(false);
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold leading-tight">Thư viện video</h1>
          {list && (
            <p className="mt-1 text-ink-soft">
              {list.jobs.length} video. Shop của bạn lưu video {list.keep_days} ngày, tải về trước khi hết hạn.
            </p>
          )}
        </div>
        <QuietButton onClick={() => { setPicking(!picking); setPicked(new Set()); setConfirmDelete(false); }}>
          {picking ? "Thôi chọn" : "Chọn nhiều"}
        </QuietButton>
      </div>
      <div className="flex flex-col gap-3">
        <label htmlFor="lib-q" className="sr-only">Tìm theo tên sản phẩm</label>
        <input id="lib-q" type="search" placeholder="Tìm theo tên sản phẩm" value={q} onChange={(e) => setQ(e.target.value)}
          className="h-12 rounded-md border-[1.5px] border-line bg-white px-3 outline-none focus:border-ink" />
        <div role="group" aria-label="Lọc video" className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
          <button type="button" aria-pressed={!recipe && !expiring} className={chip(!recipe && !expiring)}
            onClick={() => { setRecipe(""); setExpiring(false); }}>Tất cả</button>
          {recipes.map((r) => (
            <button key={r.id} type="button" aria-pressed={recipe === r.id} className={chip(recipe === r.id)}
              onClick={() => setRecipe(recipe === r.id ? "" : r.id)}>{r.title}</button>
          ))}
          <button type="button" aria-pressed={expiring} className={chip(expiring)} onClick={() => setExpiring(!expiring)}>Sắp hết hạn</button>
        </div>
      </div>
      <ErrorNote>{error}</ErrorNote>
      {list && shown.length === 0 && (
        <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
          {q || recipe || expiring ? "Không có video nào khớp." : "Chưa có video nào."}
        </p>
      )}
      <ul aria-label="Các video" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {shown.map((j) => (
          <li key={j.id}>
            <VideoCard wid={wid} job={j} selectable={picking} selected={picked.has(j.id)} onToggle={() => toggle(j.id)} />
          </li>
        ))}
      </ul>
      {picking && (
        <div className="sticky bottom-14 md:bottom-0 -mx-4 flex flex-col gap-2 border-t border-line bg-paper px-4 py-4">
          <p className="text-sm">Đã chọn {picked.size} video.</p>
          {confirmDelete ? (
            <>
              <p className="text-sm text-fail">Xóa hẳn {picked.size} video và mọi file của chúng? Không khôi phục được.</p>
              <PrimaryButton onClick={deletePicked}>Xóa hẳn</PrimaryButton>
              <QuietButton onClick={() => setConfirmDelete(false)}>Giữ lại</QuietButton>
            </>
          ) : (
            <div className="flex gap-2">
              <PrimaryButton onClick={downloadPicked} disabled={picked.size === 0}>Tải về</PrimaryButton>
              <QuietButton onClick={() => setConfirmDelete(true)} disabled={picked.size === 0}>Xóa</QuietButton>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
