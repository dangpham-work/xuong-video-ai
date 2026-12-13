"use client";

import { useState } from "react";

import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import type { ScriptHit, ScriptText, ScriptView } from "@/lib/api";

const box = "w-full rounded-md border-[1.5px] border-line bg-white px-3 py-2 text-base outline-none focus:border-ink";

type Field = "hooks" | "body" | "cta" | "caption";

/** Thay đúng cụm bị soát (không phân biệt hoa thường) bằng gợi ý của luật. */
function replaceOnce(text: string, hit: ScriptHit) {
  const at = text.toLowerCase().indexOf(hit.text.toLowerCase());
  if (at < 0) return text;
  return (text.slice(0, at) + hit.replacement + text.slice(at + hit.text.length)).replace(/\s{2,}/g, " ").trim();
}

/**
 * Trình sửa kịch bản (Figma khung 06): câu mở đầu từng phiên bản, lời thân bài, câu kêu gọi, caption.
 * Cụm dễ bị sàn quét hiện ngay dưới câu, có nút Thay / Giữ nguyên. Dùng cho duyệt kịch bản (T6.1) và sửa nhanh (T6.2).
 */
export function ScriptEditor({ view, busy, error, submitLabel, onSubmit, extra, price, onListen }: {
  view: ScriptView; busy: boolean; error: string; submitLabel: string;
  onSubmit: (script: ScriptText, price?: string) => void; extra?: React.ReactNode; price?: string | null;
  /** T6.8 (Figma khung 06): nghe thử cả bài bằng giọng đã chọn, đọc đúng chữ đang sửa. */
  onListen?: (script: ScriptText) => Promise<void>;
}) {
  const [s, setS] = useState<ScriptText>(view.script);
  const [kept, setKept] = useState<Set<string>>(new Set());
  const [priceText, setPriceText] = useState(price ?? "");
  const hitKey = (h: ScriptHit) => `${h.field}:${h.index}:${h.text}`;
  const stale = JSON.stringify(s) !== JSON.stringify(view.script); // điểm chỉ đúng với bản đã lưu

  const setLine = (field: Field, index: number | null, value: string) =>
    setS((cur) => {
      if (field === "hooks" || field === "body") {
        const list = [...cur[field]];
        list[index ?? 0] = value;
        return { ...cur, [field]: list };
      }
      return { ...cur, [field]: value };
    });

  const hitsFor = (field: Field, index: number | null) =>
    view.compliance.hits.filter((h) => h.field === field && h.index === index && !kept.has(hitKey(h)));
  const spokenFor = (field: Field, index: number | null) =>
    view.spoken.find((x) => x.field === field && x.index === index)?.spoken;

  function line(field: Field, index: number | null, label: string, max?: number) {
    const value = field === "hooks" || field === "body" ? s[field][index ?? 0] : s[field];
    const id = `${field}-${index ?? 0}`;
    const spoken = spokenFor(field, index);
    return (
      <div className="flex flex-col gap-1.5">
        <label htmlFor={id} className="text-sm font-medium">{label}</label>
        <textarea id={id} rows={field === "caption" ? 2 : 1} maxLength={max} value={value}
          onChange={(e) => setLine(field, index, e.target.value.normalize("NFC"))} className={box} />
        {spoken && <p className="text-sm text-ink-soft">Đọc thành: {spoken}</p>}
        {hitsFor(field, index).map((h) => (
          <div key={hitKey(h)} role="note" className="flex flex-wrap items-center gap-2 rounded-md bg-tape-wash px-3 py-2 text-sm">
            <span className="flex-1">
              Cụm “{h.text}” dễ bị sàn quét ({h.label.toLowerCase()}).
              {h.replacement && <> Gợi ý: “{h.replacement}”.</>}
            </span>
            {h.replacement && <QuietButton type="button" onClick={() => setLine(field, index, replaceOnce(value, h))}>Thay</QuietButton>}
            <QuietButton type="button" onClick={() => setKept(new Set(kept).add(hitKey(h)))}>Giữ nguyên</QuietButton>
          </div>
        ))}
      </div>
    );
  }

  return (
    <form className="flex flex-col gap-6" onSubmit={(e) => { e.preventDefault(); onSubmit(s, price == null ? undefined : priceText); }}>
      <div className="flex items-center gap-4 rounded-md bg-white p-4">
        <span className={`text-3xl font-bold ${view.compliance.score >= 90 ? "text-done" : "text-fail"}`}>{view.compliance.score}</span>
        <span className="text-sm text-ink-soft">
          Độ an toàn từ khóa, trên 100.{" "}
          {view.compliance.hits.length === 0 ? "Không có cụm từ cần sửa." : `Còn ${view.compliance.hits.length} cụm từ nên xem lại.`}
          {stale && " Điểm sẽ tính lại khi bạn bấm nút bên dưới."}
        </span>
      </div>

      <fieldset className="flex flex-col gap-4">
        <legend className="mb-2 font-bold">Câu mở đầu, mỗi câu một phiên bản</legend>
        {s.hooks.map((_, i) => (
          <div key={i} className="flex flex-col gap-1">
            {line("hooks", i, `Phiên bản ${i + 1}${view.compliance.per_hook[i] != null ? ` · an toàn ${view.compliance.per_hook[i]}` : ""}`, view.limits.hook)}
            {s.hooks.length > 1 && (
              <QuietButton type="button" onClick={() => setS({ ...s, hooks: s.hooks.filter((__, k) => k !== i) })}>
                Bỏ phiên bản {i + 1}
              </QuietButton>
            )}
          </div>
        ))}
        {s.hooks.length < view.max_hooks && (
          <QuietButton type="button" onClick={() => setS({ ...s, hooks: [...s.hooks, ""] })}>Thêm câu mở đầu</QuietButton>
        )}
      </fieldset>

      {price != null && (
        <div className="flex flex-col gap-1.5">
          <label htmlFor="quick-price" className="text-sm font-medium">Giá và khuyến mãi trên khung giá</label>
          <input id="quick-price" value={priceText} maxLength={80} onChange={(e) => setPriceText(e.target.value.normalize("NFC"))}
            className={`${box} h-12`} />
        </div>
      )}

      <fieldset className="flex flex-col gap-4">
        <legend className="mb-2 font-bold">Lời đọc, dùng chung cho mọi phiên bản</legend>
        {s.body.map((_, i) => <div key={i}>{line("body", i, `Câu ${i + 1}`)}</div>)}
        {line("cta", null, "Câu kêu gọi")}
      </fieldset>

      <fieldset className="flex flex-col gap-4">
        <legend className="mb-2 font-bold">Caption và hashtag</legend>
        {line("caption", null, "Caption", view.limits.caption)}
        <div className="flex flex-col gap-1.5">
          <label htmlFor="hashtags" className="text-sm font-medium">Hashtag, cách nhau bằng dấu cách</label>
          <input id="hashtags" value={s.hashtags.join(" ")} className={`${box} h-12`}
            onChange={(e) => setS({ ...s, hashtags: e.target.value.normalize("NFC").split(/\s+/).filter(Boolean) })} />
        </div>
      </fieldset>

      <div className="sticky bottom-14 md:bottom-0 -mx-4 flex flex-col gap-2 border-t border-line bg-paper px-4 py-4">
        <ErrorNote>{error}</ErrorNote>
        {onListen && <ListenButton onListen={() => onListen(s)} />}
        {extra}
        <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang lưu…" : submitLabel}</PrimaryButton>
      </div>
    </form>
  );
}

function ListenButton({ onListen }: { onListen: () => Promise<void> }) {
  const [state, setState] = useState<"" | "busy">("");
  return (
    <button type="button" disabled={state === "busy"} onClick={async () => { setState("busy"); try { await onListen(); } finally { setState(""); } }}
      className="h-12 rounded-md border-[1.5px] border-ink px-5 font-bold disabled:opacity-50">
      {state === "busy" ? "Đang đọc…" : "Nghe cả bài"}
    </button>
  );
}
