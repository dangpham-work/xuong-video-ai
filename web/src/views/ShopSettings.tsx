"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { AiKeyPanel } from "@/components/AiKeyPanel";
import { MemberList } from "@/components/MemberList";
import { api, ApiError, type ShopProfile, type Voices } from "@/lib/api";
import { optionText } from "@/lib/stations";

const box = "h-12 w-full rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink";

/** Chỉ để xem trước: video thật lấy màu chữ do máy chủ chọn (config/xvai/ho_so_shop.yaml). */
function readableText(hex: string): string {
  const ch = (i: number) => {
    const s = parseInt(hex.slice(i, i + 2), 16) / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const lum = 0.2126 * ch(1) + 0.7152 * ch(3) + 0.0722 * ch(5);
  return 1.05 / (lum + 0.05) >= 4.5 ? "#FFFFFF" : "#111111";
}

export function ShopSettings() {
  const { wid } = useParams<{ wid: string }>();
  const { reload } = useSession();
  const [shop, setShop] = useState<ShopProfile | null>(null);
  const [voices, setVoices] = useState<Voices | null>(null);
  const [color, setColor] = useState("");
  const [cta, setCta] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [logoBusy, setLogoBusy] = useState(false);
  const [logoVersion, setLogoVersion] = useState(0);

  const show = useCallback((s: ShopProfile) => {
    setShop(s);
    setColor(s.accent_color ?? "");
    setCta(s.cta ?? "");
  }, []);

  useEffect(() => {
    let live = true;
    Promise.all([api<ShopProfile>(`/w/${wid}/shop`), api<Voices>(`/w/${wid}/voices`).catch(() => null)])
      .then(([s, v]) => { if (live) { setVoices(v); show(s); } })
      .catch(() => live && setError("Không tải được hồ sơ shop"));
    return () => { live = false; };
  }, [wid, show]);

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    setErrors({});
    setSaved(false);
    try {
      show(await api<ShopProfile>(`/w/${wid}/shop`, { method: "PUT", body: JSON.stringify({ ...data, accent_color: color }) }));
      await reload();
      setSaved(true);
    } catch (err) {
      const fields = (err as ApiError).data && ((err as ApiError).data as { errors?: Record<string, string> }).errors;
      if (fields) setErrors(fields as Record<string, string>);
      setError(err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
    } finally {
      setBusy(false);
    }
  }

  async function uploadLogo(file: File | undefined) {
    if (!file) return;
    const body = new FormData();
    body.set("file", file);
    setLogoBusy(true);
    setError("");
    try {
      const s = await api<ShopProfile>(`/w/${wid}/shop/logo`, { method: "PUT", body });
      setShop((prev) => (prev ? { ...prev, has_logo: s.has_logo } : s));
      setLogoVersion((n) => n + 1);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không tải được logo");
    } finally {
      setLogoBusy(false);
    }
  }

  async function removeLogo() {
    setError("");
    try {
      await api(`/w/${wid}/shop/logo`, { method: "DELETE" });
      setShop((prev) => (prev ? { ...prev, has_logo: false } : prev));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không xóa được logo");
    }
  }

  if (!shop) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const accent = /^#[0-9A-Fa-f]{6}$/.test(color) ? color.toUpperCase() : "";
  const logoUrl = `/api/app/w/${wid}/shop/logo?v=${logoVersion}`;
  const voiceOptions = [...(voices?.builtin ?? []), ...(voices?.own ?? [])];

  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold leading-tight">Hồ sơ shop</h1>
        <p className="mt-1 text-ink-soft">Điền một lần. Video tạo sau đó tự có logo, màu và câu kêu gọi của shop. Video đã tạo giữ nguyên.</p>
      </div>

      <div className="flex flex-col gap-5 md:flex-row-reverse md:items-start">
        {/* Xem trước khung 9:16: logo góc trên phải, hộp câu kêu gọi theo màu shop. */}
        <figure aria-label="Xem trước" className="relative mx-auto aspect-[9/16] w-40 shrink-0 overflow-hidden rounded-md bg-ink-2 md:mx-0">
          {shop.has_logo && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={logoUrl} alt="Logo shop" className="absolute right-[6%] top-[3%] max-h-[6%] max-w-[14%] object-contain" />
          )}
          <span className="absolute inset-x-[6%] bottom-[32%] rounded px-1.5 py-1 text-center text-[10px] font-bold leading-tight"
            style={{ background: accent || "#FFA500", color: accent ? readableText(accent) : "#FFFFFF" }}>
            {cta || "Câu kêu gọi do kịch bản chọn"}
          </span>
          <figcaption className="sr-only">Vị trí logo và hộp câu kêu gọi trên video</figcaption>
        </figure>

        <div className="flex min-w-0 flex-1 flex-col gap-3">
          <h2 className="font-bold">Logo</h2>
          <p className="text-sm text-ink-soft">PNG, JPG hoặc WEBP, tối đa {shop.options.logo_max_mb} MB. Nên dùng ảnh nền trong suốt.</p>
          <div className="flex flex-wrap items-center gap-3">
            {shop.has_logo ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={logoUrl} alt="Logo hiện tại" className="size-16 rounded-md bg-white object-contain p-1" />
            ) : <span className="text-sm text-ink-soft">Chưa có logo.</span>}
            <label className="cursor-pointer rounded-md border-[1.5px] border-ink px-3 py-2 text-sm font-bold">
              {logoBusy ? "Đang tải…" : shop.has_logo ? "Đổi logo" : "Tải logo"}
              <input type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" aria-label="File logo"
                disabled={logoBusy} onChange={(e) => uploadLogo(e.target.files?.[0])} />
            </label>
            {shop.has_logo && <QuietButton onClick={removeLogo}>Xóa logo</QuietButton>}
          </div>
        </div>
      </div>

      <form onSubmit={save} className="flex flex-col gap-4" noValidate>
        <Field label="Tên shop" name="name" required maxLength={120} defaultValue={shop.name} />
        {errors.name && <p className="text-sm text-fail">{errors.name}</p>}

        <div className="flex flex-col gap-1.5">
          <label htmlFor="industry" className="text-sm font-medium">Ngành hàng</label>
          <select id="industry" name="industry" defaultValue={shop.industry ?? ""} className={box}>
            <option value="">Chưa chọn</option>
            {shop.options.industries.map((x) => <option key={x} value={x}>{x}</option>)}
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="accent" className="text-sm font-medium">Màu chính</label>
          <div className="flex items-center gap-2">
            <input type="color" aria-label="Chọn màu" value={accent || "#FFA500"} onChange={(e) => setColor(e.target.value.toUpperCase())}
              className="h-12 w-14 shrink-0 cursor-pointer rounded-md border-[1.5px] border-line bg-white p-1" />
            <input id="accent" value={color} onChange={(e) => setColor(e.target.value)} placeholder="#FF5722" maxLength={7}
              className={box} />
            {color && <QuietButton type="button" onClick={() => setColor("")}>Bỏ màu</QuietButton>}
          </div>
          <p className="text-sm text-ink-soft">Dùng cho hộp câu kêu gọi và giá. Màu quá nhạt thì chữ tự đổi sang màu tối cho dễ đọc.</p>
          {errors.accent_color && <p className="text-sm text-fail">{errors.accent_color}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="cta" className="text-sm font-medium">Câu kêu gọi cuối video</label>
          <input id="cta" name="cta" value={cta} onChange={(e) => setCta(e.target.value)} maxLength={shop.options.cta_max}
            placeholder="Ví dụ: Ghé shop, freeship đơn từ 99k!" className={box} />
          <p className="text-sm text-ink-soft">{cta.length}/{shop.options.cta_max} ký tự. Để trống thì kịch bản tự chọn câu.</p>
          {errors.cta && <p className="text-sm text-fail">{errors.cta}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="default_voice" className="text-sm font-medium">Giọng đọc mặc định</label>
          <select id="default_voice" name="default_voice" defaultValue={shop.default_voice ?? ""} className={box}>
            <option value="">Theo công thức</option>
            {voiceOptions.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
          </select>
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="default_template" className="text-sm font-medium">Kiểu dựng mặc định</label>
          <select id="default_template" name="default_template" defaultValue={shop.default_template ?? ""} className={box}>
            <option value="">Theo công thức</option>
            {shop.options.templates.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
          </select>
          {errors.default_template && <p className="text-sm text-fail">{errors.default_template}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="subtitle_font" className="text-sm font-medium">Phông chữ phụ đề</label>
          <select id="subtitle_font" name="subtitle_font" defaultValue={shop.subtitle_font ?? ""} className={box}>
            <option value="">Mặc định (Be Vietnam Pro)</option>
            {shop.options.fonts.map((f) => <option key={f} value={f} style={{ fontFamily: f }}>{f}</option>)}
          </select>
          {errors.subtitle_font && <p className="text-sm text-fail">{errors.subtitle_font}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="compliance_mode" className="text-sm font-medium">Từ khóa dễ bị sàn quét</label>
          <select id="compliance_mode" name="compliance_mode" defaultValue={shop.compliance_mode ?? ""} className={box}>
            <option value="">Theo công thức</option>
            {shop.options.compliance_modes.map((m) => <option key={m} value={m}>{optionText(m)}</option>)}
          </select>
          {errors.compliance_mode && <p className="text-sm text-fail">{errors.compliance_mode}</p>}
        </div>

        <ErrorNote>{error}</ErrorNote>
        {saved && <p role="status" className="text-sm font-medium text-done">Đã lưu hồ sơ shop.</p>}
        <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang lưu…" : "Lưu hồ sơ"}</PrimaryButton>
      </form>
      <AiKeyPanel />
      <MemberList />
    </section>
  );
}
