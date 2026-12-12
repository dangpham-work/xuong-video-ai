"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ErrorNote, PrimaryButton } from "@/components/ui";
import { useSession } from "@/components/Session";
import { api, errorText, type BatchEstimate, type BatchResult, type ProductList, type Recipe, type ShopProfile, type Voices } from "@/lib/api";
import { optionText } from "@/lib/stations";

const RECIPE = "ban_hang_tu_clip";
const box = "h-10 w-full rounded-md border-[1.5px] border-line bg-white px-2 text-sm outline-none focus:border-ink";

type Row = { style: string; voice: string };

/** Sản xuất hàng loạt (Figma khung 10): mỗi sản phẩm đã chọn thành một video, chỉnh riêng kiểu dựng và giọng từng dòng. */
export function Batch() {
  const { wid } = useParams<{ wid: string }>();
  const { reload } = useSession();
  const [list, setList] = useState<ProductList | null>(null);
  const [styles, setStyles] = useState<string[]>([]);
  const [voices, setVoices] = useState<Voices | null>(null);
  const [common, setCommon] = useState({ template_style: "hook_can_canh", voice: "vieneu:Trúc Ly", variants: 3, duration: 30 });
  const [rows, setRows] = useState<Record<string, Row>>({});
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [estimate, setEstimate] = useState<BatchEstimate | null>(null);
  const [results, setResults] = useState<Record<string, BatchResult>>({});
  const [imported, setImported] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadProducts = useCallback(() => api<ProductList>(`/w/${wid}/products`).then((l) => {
    setList(l);
    setChosen((cur) => cur.size ? cur : new Set(l.products.filter((p) => p.images.length).map((p) => p.id)));
  }), [wid]);

  useEffect(() => {
    loadProducts().catch((err) => setError(errorText(err)));
    api<Recipe>(`/w/${wid}/recipes/${RECIPE}`).then((r) => setStyles(r.inputs.find((i) => i.key === "template_style")?.options ?? [])).catch(() => undefined);
    api<Voices>(`/w/${wid}/voices`).then(setVoices).catch(() => undefined);
    api<ShopProfile>(`/w/${wid}/shop`).then((s) => setCommon((c) => ({
      ...c, ...(s.default_template ? { template_style: s.default_template } : {}), ...(s.default_voice ? { voice: s.default_voice } : {}),
    }))).catch(() => undefined);
  }, [wid, loadProducts]);

  const items = useMemo(() => (list?.products ?? []).filter((p) => chosen.has(p.id) && p.images.length).map((p) => ({
    product_id: p.id, template_style: rows[p.id]?.style || undefined, voice: rows[p.id]?.voice || undefined,
  })), [list, chosen, rows]);

  useEffect(() => {
    if (items.length === 0) return;
    const t = setTimeout(() => {
      api<BatchEstimate>(`/w/${wid}/batch/estimate`, { method: "POST", body: JSON.stringify({ common, items }) })
        .then(setEstimate).catch(() => setEstimate(null));
    }, 250);
    return () => clearTimeout(t);
  }, [wid, common, items]);

  const voiceOptions = [...(voices?.own ?? []), ...(voices?.builtin ?? [])];
  const setRow = (id: string, patch: Partial<Row>) =>
    setRows((cur) => ({ ...cur, [id]: { ...(cur[id] ?? { style: "", voice: "" }), ...patch } }));

  async function importFile(file: File) {
    setError("");
    setImported("");
    const body = new FormData();
    body.set("file", file);
    try {
      const r = await api<{ created: number; errors: { row: number; message: string }[] }>(`/w/${wid}/products/import`, { method: "POST", body });
      setImported(`Đã thêm ${r.created} sản phẩm.${r.errors.length ? ` Bỏ qua ${r.errors.length} dòng: ${r.errors.map((e) => `dòng ${e.row} (${e.message})`).join(", ")}.` : ""} Thêm ảnh cho từng sản phẩm ở trang Sản phẩm.`);
      await loadProducts();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function runAll() {
    setBusy(true);
    setError("");
    try {
      const r = await api<{ results: BatchResult[] }>(`/w/${wid}/batch`, { method: "POST", body: JSON.stringify({ common, items }) });
      setResults(Object.fromEntries(r.results.map((x) => [x.product_id, x])));
      await reload();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  if (!list) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const ready = list.products.filter((p) => p.images.length).length;
  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold leading-tight">Sản xuất hàng loạt</h1>
          <p className="mt-1 text-ink-soft">Đưa danh sách sản phẩm vào, xưởng làm video cho từng dòng. Ảnh của sản phẩm dùng làm clip.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href={`/api/app/w/${wid}/products/import-template.csv`} download
            className="flex h-10 items-center rounded-md border-[1.5px] border-ink px-3 text-sm font-bold">Tải file mẫu</a>
          <label className="flex h-10 cursor-pointer items-center rounded-md bg-ink px-3 text-sm font-bold text-paper">
            Nhập từ Excel
            <input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" className="sr-only"
              onChange={(e) => { const f = e.target.files?.[0]; if (f) void importFile(f); e.target.value = ""; }} />
          </label>
        </div>
      </div>
      {imported && <p role="status" className="rounded-md bg-tape-wash p-3 text-sm">{imported}</p>}

      <fieldset className="grid grid-cols-2 gap-3 rounded-md bg-white p-4 sm:grid-cols-4">
        <legend className="sr-only">Thiết lập chung</legend>
        <label className="flex flex-col gap-1 text-sm font-medium">Kiểu dựng
          <select value={common.template_style} onChange={(e) => setCommon({ ...common, template_style: e.target.value })} className={box}>
            {styles.map((s) => <option key={s} value={s}>{optionText(s)}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">Giọng đọc
          <select value={common.voice} onChange={(e) => setCommon({ ...common, voice: e.target.value })} className={box}>
            {voiceOptions.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">Số phiên bản mỗi sản phẩm
          <input type="number" min={1} max={5} value={common.variants} className={box}
            onChange={(e) => setCommon({ ...common, variants: Math.max(1, Math.min(5, Number(e.target.value) || 1)) })} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium">Độ dài (giây)
          <input type="number" min={10} max={90} value={common.duration} className={box}
            onChange={(e) => setCommon({ ...common, duration: Math.max(10, Math.min(90, Number(e.target.value) || 30)) })} />
        </label>
        <button type="button" onClick={() => setRows({})} className="col-span-2 h-10 rounded-md border-[1.5px] border-ink text-sm font-bold sm:col-span-4">
          Áp dụng cho tất cả
        </button>
      </fieldset>

      <ErrorNote>{error}</ErrorNote>
      {list.products.length === 0 ? (
        <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-ink-soft">
          Chưa có sản phẩm. <Link href={`/w/${wid}/san-pham`} className="font-medium text-ink underline">Thêm sản phẩm</Link> hoặc nhập từ Excel.
        </p>
      ) : (
        <ul aria-label="Sản phẩm" className="flex flex-col gap-2">
          {list.products.map((p) => {
            const missing = p.images.length === 0;
            const res = results[p.id];
            return (
              <li key={p.id} className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-2 rounded-md bg-white p-3 sm:grid-cols-[auto_2fr_1fr_1fr_auto] sm:items-center">
                <input type="checkbox" aria-label={`Chọn ${p.name}`} disabled={missing} checked={chosen.has(p.id) && !missing}
                  onChange={(e) => setChosen((cur) => { const n = new Set(cur); if (e.target.checked) n.add(p.id); else n.delete(p.id); return n; })}
                  className="size-5 accent-ink" />
                <span className="min-w-0">
                  <span className="block truncate font-medium">{p.name}</span>
                  <span className="block text-sm text-ink-soft">{[p.price, `${p.images.length} ảnh`].filter(Boolean).join(" · ")}</span>
                </span>
                <select aria-label={`Kiểu dựng của ${p.name}`} value={rows[p.id]?.style || common.template_style} disabled={missing}
                  onChange={(e) => setRow(p.id, { style: e.target.value })} className={`${box} col-span-2 sm:col-span-1`}>
                  {styles.map((s) => <option key={s} value={s}>{optionText(s)}</option>)}
                </select>
                <select aria-label={`Giọng của ${p.name}`} value={rows[p.id]?.voice || common.voice} disabled={missing}
                  onChange={(e) => setRow(p.id, { voice: e.target.value })} className={`${box} col-span-2 sm:col-span-1`}>
                  {voiceOptions.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
                </select>
                <span className="col-span-2 text-sm sm:col-span-1 sm:text-right">
                  {res?.job_id ? <Link href={`/w/${wid}/jobs/${res.job_id}`} className="font-bold text-done underline">Đã tạo, xem tiến độ</Link>
                    : res?.error ? <span className="text-fail">{res.error}</span>
                    : missing ? <span className="font-bold text-fail">Thiếu clip</span> : <span className="text-done">Sẵn sàng</span>}
                </span>
              </li>
            );
          })}
        </ul>
      )}

      <div className="sticky bottom-14 md:bottom-0 -mx-4 flex flex-col gap-2 border-t border-line bg-paper px-4 py-4">
        <p className="text-sm">
          <span className="font-bold">Đã chọn {items.length} trên {ready} sản phẩm có ảnh.</span>{" "}
          {estimate && items.length > 0 && (
            <span className="text-ink-soft">
              {estimate.videos} video, {estimate.credits} credit. Số dư còn lại {(estimate.balance - estimate.credits).toLocaleString("vi-VN")} credit.
            </span>
          )}
        </p>
        {estimate && !estimate.enough && items.length > 0 ? (
          <Link href={`/w/${wid}/vi`} className="flex h-12 items-center justify-center rounded-md bg-tape px-5 font-bold text-ink">Nạp thêm credit</Link>
        ) : (
          <PrimaryButton onClick={runAll} disabled={busy || items.length === 0}>
            {busy ? "Đang tạo video…" : `Chạy ${items.length} sản phẩm`}
          </PrimaryButton>
        )}
      </div>
    </section>
  );
}
