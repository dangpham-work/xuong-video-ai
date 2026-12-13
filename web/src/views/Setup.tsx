"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { AiKeyPanel } from "@/components/AiKeyPanel";
import { useSession } from "@/components/Session";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, errorText, type SetupStatus, type SetupStepId, type ShopProfile, type Voices } from "@/lib/api";

const box = "h-12 w-full rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink";
const TITLES: Record<SetupStepId, string> = {
  shop: "Thông tin shop", product: "Sản phẩm đầu tiên", voice: "Giọng đọc", ai_key: "Khóa AI",
};
/** Các ô hồ sơ gửi lại khi lưu bước 1, để không xóa mất giá trị đã có (PUT ghi đè cả hồ sơ). */
const PROFILE_KEYS = ["name", "industry", "accent_color", "cta", "default_voice", "default_template",
  "subtitle_font", "compliance_mode"] as const;

function fieldErrors(err: unknown): string {
  const fields = err instanceof ApiError && (err.data as { errors?: Record<string, string> } | null)?.errors;
  return fields ? Object.values(fields).join(". ") : errorText(err);
}

/** Màn thiết lập 4 bước (Kế hoạch 4, T4.6). Bước 4 chỉ có ở gói Tự có khóa. */
export function Setup() {
  const { wid } = useParams<{ wid: string }>();
  const { reload } = useSession();
  const [status, setStatus] = useState<SetupStatus | null>(null);
  const [shop, setShop] = useState<ShopProfile | null>(null);
  const [voices, setVoices] = useState<Voices | null>(null);
  const [step, setStep] = useState<SetupStepId | "xong" | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    const [st, sh] = await Promise.all([api<SetupStatus>(`/w/${wid}/setup`), api<ShopProfile>(`/w/${wid}/shop`)]);
    setStatus(st);
    setShop(sh);
    return st;
  }, [wid]);

  useEffect(() => {
    let live = true;
    Promise.all([api<SetupStatus>(`/w/${wid}/setup`), api<ShopProfile>(`/w/${wid}/shop`),
      api<Voices>(`/w/${wid}/voices`).catch(() => null)])
      .then(([st, sh, v]) => {
        if (!live) return;
        setStatus(st);
        setShop(sh);
        setVoices(v);
        setStep(st.next ?? "xong");
      })
      .catch(() => live && setError("Không tải được màn thiết lập"));
    return () => { live = false; };
  }, [wid]);

  if (!status || !shop || !step) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const order = status.steps.map((s) => s.id);
  const index = step === "xong" ? order.length : order.indexOf(step);

  function after(current: SetupStepId) {
    const i = order.indexOf(current);
    setError("");
    setStep(order[i + 1] ?? "xong");
  }

  async function run(current: SetupStepId, fn: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await fn();
      await refresh();
      after(current);
    } catch (err) {
      setError(fieldErrors(err));
    } finally {
      setBusy(false);
    }
  }

  function saveShop(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = Object.fromEntries(new FormData(e.currentTarget));
    if (!form.industry) { setError("Hãy chọn ngành hàng"); return; }
    const body: Record<string, unknown> = {};
    for (const k of PROFILE_KEYS) body[k] = shop?.[k] ?? null;
    void run("shop", async () => {
      await api(`/w/${wid}/shop`, { method: "PUT", body: JSON.stringify({ ...body, ...form }) });
      await reload();
    });
  }

  function saveProduct(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = Object.fromEntries(new FormData(e.currentTarget));
    void run("product", () => api(`/w/${wid}/products`, { method: "POST", body: JSON.stringify(form) }));
  }

  function saveVoice(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const voice = String(new FormData(e.currentTarget).get("voice") ?? "");
    if (!voice) { setError("Hãy chọn một giọng"); return; }
    void run("voice", () => api(`/w/${wid}/shop/default-voice`, { method: "PUT", body: JSON.stringify({ voice }) }));
  }

  const voiceOptions = [...(voices?.builtin ?? []), ...(voices?.own ?? [])];
  const skip = (current: SetupStepId) => <QuietButton type="button" onClick={() => after(current)}>Bỏ qua bước này</QuietButton>;
  const actions = (current: SetupStepId, label: string): ReactNode => (
    <div className="flex flex-wrap items-center gap-2">
      <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang lưu…" : label}</PrimaryButton>
      {skip(current)}
    </div>
  );

  return (
    <section className="mx-auto flex w-full max-w-xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold leading-tight">Thiết lập shop</h1>
        <p className="mt-1 text-ink-soft">Điền một lần, mỗi video sau tự dùng. Thoát giữa chừng thì lần sau vào tiếp đúng bước.</p>
      </div>

      <ol aria-label="Các bước" className="flex gap-2">
        {status.steps.map((s, i) => (
          <li key={s.id} aria-current={s.id === step ? "step" : undefined} className="flex min-w-0 flex-1 flex-col gap-1">
            <span className={`h-1.5 rounded-full ${s.done || i < index ? "bg-ink" : s.id === step ? "bg-tape" : "bg-line"}`} />
            <span className={`truncate text-xs ${s.id === step ? "font-bold" : "text-ink-soft"}`}>{i + 1}. {TITLES[s.id]}</span>
          </li>
        ))}
      </ol>

      {step !== "xong" && <h2 className="text-lg font-bold">Bước {index + 1}/{order.length}: {TITLES[step]}</h2>}

      {step === "shop" && (
        <form onSubmit={saveShop} className="flex flex-col gap-4" noValidate>
          <Field label="Tên shop" name="name" required maxLength={120} defaultValue={shop.name} />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="setup-industry" className="text-sm font-medium">Ngành hàng</label>
            <select id="setup-industry" name="industry" defaultValue={shop.industry ?? ""} className={box}>
              <option value="">Chọn ngành hàng</option>
              {shop.options.industries.map((x) => <option key={x} value={x}>{x}</option>)}
            </select>
          </div>
          <Field label="Câu kêu gọi cuối video" name="cta" maxLength={shop.options.cta_max} defaultValue={shop.cta ?? ""}
            placeholder="Ví dụ: Ghé shop, freeship đơn từ 99k!" hint="Để trống thì kịch bản tự chọn câu." />
          <p className="text-sm text-ink-soft">Logo và màu shop chỉnh sau ở <Link href={`/w/${wid}/shop`} className="underline">Cài đặt shop</Link>.</p>
          <ErrorNote>{error}</ErrorNote>
          {actions("shop", "Lưu và tiếp tục")}
        </form>
      )}

      {step === "product" && (
        <form onSubmit={saveProduct} className="flex flex-col gap-4" noValidate>
          <p className="text-sm text-ink-soft">Lưu sản phẩm một lần, lúc tạo video chỉ cần chọn. Thêm ảnh ở trang Sản phẩm.</p>
          <Field label="Tên sản phẩm" name="name" required maxLength={120} />
          <Field label="Giá bán & khuyến mãi" name="price" maxLength={80} placeholder="Ví dụ: 199k, mua 2 tặng 1" />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="setup-highlights" className="text-sm font-medium">Điểm nổi bật (mỗi dòng một ý)</label>
            <textarea id="setup-highlights" name="highlights" rows={4} maxLength={1000}
              className="rounded-md border-[1.5px] border-line bg-white p-3 text-base outline-none focus:border-ink" />
          </div>
          <ErrorNote>{error}</ErrorNote>
          {actions("product", "Lưu sản phẩm")}
        </form>
      )}

      {step === "voice" && (
        <form onSubmit={saveVoice} className="flex flex-col gap-4" noValidate>
          <div className="flex flex-col gap-1.5">
            <label htmlFor="setup-voice" className="text-sm font-medium">Giọng đọc mặc định</label>
            <select id="setup-voice" name="voice" defaultValue={shop.default_voice ?? ""} className={box}>
              <option value="">Chọn giọng</option>
              {voiceOptions.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
            </select>
            <p className="text-sm text-ink-soft">Nghe thử từng giọng ở trang <Link href={`/w/${wid}/giong`} className="underline">Giọng đọc</Link>.</p>
          </div>
          <ErrorNote>{error}</ErrorNote>
          {actions("voice", "Dùng giọng này")}
        </form>
      )}

      {step === "ai_key" && (
        <div className="flex flex-col gap-3">
          <AiKeyPanel alwaysShow onSaved={() => { void refresh().then(() => after("ai_key")); }} />
          <div>{skip("ai_key")}</div>
        </div>
      )}

      {step === "xong" && (
        <div className="flex flex-col gap-3 rounded-md bg-white p-4">
          <h2 className="text-lg font-bold">{status.done ? "Shop đã sẵn sàng" : "Xong phần bạn chọn"}</h2>
          {!status.done && (
            <p className="text-sm text-ink-soft">
              Còn {status.steps.filter((s) => !s.done).length} bước bỏ qua. Quay lại bất cứ lúc nào ở Tổng quan.
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Link href={`/w/${wid}/tao`} className="flex h-12 items-center rounded-md bg-tape px-5 font-bold text-ink">Tạo video đầu tiên</Link>
            <Link href={`/w/${wid}`} className="flex h-12 items-center px-3 font-medium underline underline-offset-4">Về Tổng quan</Link>
          </div>
        </div>
      )}
    </section>
  );
}
