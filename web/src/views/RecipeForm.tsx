"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import { collectInputs, RecipeField } from "@/components/RecipeField";
import { useSession } from "@/components/Session";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { takePendingFiles } from "@/lib/pending";
import { api, ApiError, type Estimate, type FormTemplate, type JobDetail, type ProductList, type Recipe, type ShopProfile, type Voices } from "@/lib/api";

/** Ô nhập nhận giá trị mặc định từ hồ sơ shop (T4.3). Vẫn sửa được trên form. */
const SHOP_DEFAULTS: Record<string, keyof ShopProfile> = { voice: "default_voice", template_style: "default_template", compliance_mode: "compliance_mode" };

function withShopDefaults(r: Recipe, shop: ShopProfile | null): Recipe {
  return {
    ...r,
    inputs: r.inputs.map((i) => {
      // T6.1: trên web, mặc định duyệt lời trước khi dựng (API và CLI để tắt).
      if (i.key === "review_script") return { ...i, default: true };
      if (!shop) return i;
      const value = SHOP_DEFAULTS[i.key] ? shop[SHOP_DEFAULTS[i.key]] : null;
      if (typeof value !== "string" || !value) return i;
      if (i.type === "select" && !i.options?.includes(value)) return i;
      return { ...i, default: value };
    }),
  };
}

/** Chọn sản phẩm đã lưu (T4.4): điền tên, giá, điểm nổi bật vào form; ảnh do máy chủ chép vào job. */
function ProductPicker({ wid, recipe, list, chosen, onChoose }: {
  wid: string; recipe: Recipe; list: ProductList; chosen: string; onChoose: (id: string) => void;
}) {
  const product = list.products.find((p) => p.id === chosen);
  const fileKeys = recipe.inputs.filter((i) => i.type === "files").map((i) => i.key);
  const imageField = recipe.inputs.find((i) => i.key === list.fill.image_fields.find((k) => fileKeys.includes(k)));
  if (list.products.length === 0) {
    return (
      <p className="text-sm text-ink-soft">
        Hay bán sản phẩm này? <Link href={`/w/${wid}/san-pham`} className="font-medium text-ink underline">Lưu sản phẩm</Link> để lần sau khỏi gõ lại.
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-1.5 rounded-md bg-tape-wash p-3">
      <label htmlFor="product_id" className="text-sm font-medium">Sản phẩm đã lưu</label>
      <select id="product_id" value={chosen} onChange={(e) => onChoose(e.target.value)}
        className="h-12 w-full rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink">
        <option value="">Không dùng, tự nhập</option>
        {list.products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
      {product && (
        <p className="text-sm text-ink-soft">
          Đã điền tên, giá và điểm nổi bật, bạn vẫn sửa được.
          {imageField && product.images.length > 0 && ` Ô "${imageField.label}" để trống thì dùng ${product.images.length} ảnh của sản phẩm.`}
        </p>
      )}
      {product && imageField && product.images.length > 0 && (
        <ul aria-label="Ảnh của sản phẩm" className="flex gap-2">
          {product.images.map((name, i) => (
            // eslint-disable-next-line @next/next/no-img-element
            <li key={name}><img src={`/api/app/w/${wid}/products/${product.id}/images/${name}`} alt={`Ảnh ${i + 1}`}
              className="size-12 rounded bg-white object-cover" /></li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function RecipeForm() {
  const { wid, rid } = useParams<{ wid: string; rid: string }>();
  const router = useRouter();
  const { me } = useSession();
  const planActive = me.workspaces.find((w) => w.id === wid)?.plan_active ?? false;
  const formRef = useRef<HTMLFormElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onChangeRef = useRef<(() => void) | null>(null);
  const [recipe, setRecipe] = useState<Recipe | null>(null);
  const [voices, setVoices] = useState<Voices | null>(null);
  const [products, setProducts] = useState<ProductList | null>(null);
  const [productId, setProductId] = useState("");
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reviewChecked, setReviewChecked] = useState(true);
  const [sourceJob, setSourceJob] = useState<{ id: string; files: number } | null>(null);

  useEffect(() => {
    let live = true;
    const noVoices: Voices = { builtin: [], own: [], consent_text: "" };
    // Lấy giọng trước khi hiện form, để ô chọn giọng không đổi dưới tay người dùng.
    Promise.all([api<Recipe>(`/w/${wid}/recipes/${rid}`), api<Voices>(`/w/${wid}/voices`).catch(() => noVoices),
      api<ShopProfile>(`/w/${wid}/shop`).catch(() => null), api<ProductList>(`/w/${wid}/products`).catch(() => null)])
      .then(([r, v, shop, list]) => { if (live) { setVoices(v); setProducts(list); setRecipe(withShopDefaults(r, shop)); } })
      .catch((err) => live && setError(err instanceof ApiError ? err.message : "Không tải được công thức"));
    return () => { live = false; };
  }, [wid, rid]);

  // T6.4: clip thả ở trang Tổng quan, hoặc link dán ở đó, điền sẵn vào form.
  useEffect(() => {
    const form = formRef.current;
    if (!recipe || !form) return;
    const params = new URLSearchParams(window.location.search);
    const link = params.get("link");
    const links = form.elements.namedItem("video_links");
    if (link && links instanceof HTMLTextAreaElement && !links.value) links.value = link;
    const from = params.get("tu-job"); // T6.5: "Tạo bản mới từ video này"
    const fill = (inputs: Record<string, unknown>) => {
      for (const i of recipe.inputs) {
        const el = form.elements.namedItem(i.key);
        const value = inputs[i.key];
        if (value == null || i.type === "files") continue;
        if (el instanceof HTMLInputElement && i.type === "checkbox") el.checked = Boolean(value);
        else if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement) el.value = String(value);
      }
      onChangeRef.current?.();
    };
    const mau = params.get("mau"); // T6.6: dùng lại mẫu đã lưu
    if (mau) {
      api<{ templates: FormTemplate[] }>(`/w/${wid}/templates`)
        .then((r) => { const t = r.templates.find((x) => x.id === mau); if (t) fill(t.inputs); })
        .catch(() => undefined);
    }
    if (from) {
      api<JobDetail>(`/w/${wid}/jobs/${from}`).then((j) => {
        const inputs = j.inputs ?? {};
        fill(inputs);
        const count = recipe.inputs.filter((i) => i.type === "files")
          .reduce((n, i) => n + (Array.isArray(inputs[i.key]) ? (inputs[i.key] as unknown[]).length : 0), 0);
        setSourceJob({ id: from, files: count });
      }).catch(() => setError("Không đọc được video cũ, hãy điền lại"));
    }
    const files = params.get("tu") === "trang-chu" ? takePendingFiles() : [];
    const field = recipe.inputs.find((i) => i.type === "files");
    const input = field && form.elements.namedItem(field.key);
    if (files.length && input instanceof HTMLInputElement) {
      const dt = new DataTransfer();
      files.forEach((f) => dt.items.add(f));
      input.files = dt.files;
    }
  }, [recipe, wid]);

  const refreshEstimate = useCallback(() => {
    if (!recipe || !formRef.current) return;
    const inputs = collectInputs(formRef.current, recipe.inputs);
    api<Estimate>(`/w/${wid}/jobs/estimate`, { method: "POST", body: JSON.stringify({ recipe_id: recipe.id, inputs }) })
      .then(setEstimate).catch(() => setEstimate(null));
  }, [recipe, wid]);

  useEffect(() => {
    if (!recipe) return;
    const t = setTimeout(refreshEstimate, 0);
    return () => clearTimeout(t);
  }, [recipe, refreshEstimate]);

  function onChange() {
    const box = formRef.current?.elements.namedItem("review_script");
    setReviewChecked(box instanceof HTMLInputElement ? box.checked : false);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(refreshEstimate, 300);
  }

  useEffect(() => { onChangeRef.current = onChange; });

  function chooseProduct(id: string) {
    setProductId(id);
    const product = products?.products.find((p) => p.id === id);
    const form = formRef.current;
    if (!product || !form || !products) return;
    for (const [key, attr] of Object.entries(products.fill.text_fields)) {
      const el = form.elements.namedItem(key);
      if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement) el.value = product[attr] ?? "";
    }
    onChange();
  }

  const [saving, setSaving] = useState<"" | "naming" | "saved">("");
  const [templateName, setTemplateName] = useState("");

  async function saveTemplate() {
    if (!recipe || !formRef.current) return;
    setError("");
    try {
      await api(`/w/${wid}/templates`, { method: "POST", body: JSON.stringify({
        name: templateName.normalize("NFC").trim(), recipe_id: recipe.id, inputs: collectInputs(formRef.current, recipe.inputs),
      }) });
      setSaving("saved");
      setTemplateName("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không lưu được mẫu");
    }
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!recipe) return;
    const form = e.currentTarget;
    const body = new FormData();
    body.set("recipe_id", recipe.id);
    if (productId) body.set("product_id", productId);
    if (sourceJob) body.set("source_job", sourceJob.id);
    body.set("inputs", JSON.stringify(collectInputs(form, recipe.inputs)));
    for (const i of recipe.inputs.filter((x) => x.type === "files")) {
      const el = form.elements.namedItem(i.key) as HTMLInputElement | null;
      for (const f of Array.from(el?.files ?? [])) body.append(i.key, f);
    }
    setBusy(true);
    setError("");
    setErrors({});
    try {
      const { job_id } = await api<{ job_id: string }>(`/w/${wid}/jobs`, { method: "POST", body });
      router.push(`/w/${wid}/jobs/${job_id}`);
      setBusy(false); // Next giữ trạng thái trang khi quay lại form: không để nút kẹt ở "Đang tải"
    } catch (err) {
      setBusy(false);
      const fieldErrors = (err as ApiError).data && ((err as ApiError).data as { errors?: unknown }).errors;
      if (fieldErrors && typeof fieldErrors === "object" && !Array.isArray(fieldErrors)) setErrors(fieldErrors as Record<string, string>);
      else if (Array.isArray(fieldErrors)) setError(fieldErrors.join(". "));
      setError((prev) => prev || (err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại"));
      refreshEstimate();
    }
  }

  if (!recipe) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const reviewOn = reviewChecked && recipe.inputs.some((i) => i.key === "review_script");
  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold leading-tight">{recipe.title}</h1>
          <p className="mt-1 text-ink-soft">{recipe.description}</p>
        </div>
        {saving === "" && <QuietButton type="button" onClick={() => setSaving("naming")}>Lưu thành mẫu</QuietButton>}
        {saving === "saved" && <p role="status" className="text-sm font-medium text-done">Đã lưu mẫu</p>}
      </div>
      {saving === "naming" && (
        <div className="flex flex-col gap-2 rounded-md bg-white p-3">
          <label htmlFor="template-name" className="text-sm font-medium">Tên mẫu (không lưu clip, chỉ lưu các ô đã điền)</label>
          <input id="template-name" value={templateName} maxLength={60} onChange={(e) => setTemplateName(e.target.value)}
            className="h-12 rounded-md border-[1.5px] border-line bg-white px-3 outline-none focus:border-ink" />
          <div className="flex gap-2">
            <PrimaryButton type="button" onClick={saveTemplate} disabled={!templateName.trim()}>Lưu mẫu</PrimaryButton>
            <QuietButton type="button" onClick={() => setSaving("")}>Bỏ qua</QuietButton>
          </div>
        </div>
      )}
      <form ref={formRef} onSubmit={submit} onChange={onChange} className="flex flex-col gap-4" noValidate>
        {products && recipe.inputs.some((i) => i.key in products.fill.text_fields) && (
          <ProductPicker wid={wid} recipe={recipe} list={products} chosen={productId} onChoose={chooseProduct} />
        )}
        {sourceJob && sourceJob.files > 0 && (
          <p className="rounded-md bg-tape-wash p-3 text-sm">
            Đã điền theo video cũ. Ô file để trống thì xưởng dùng lại {sourceJob.files} clip của video đó.
          </p>
        )}
        {recipe.inputs.map((i) => <RecipeField key={i.key} input={i} error={errors[i.key]} voices={voices} />)}
        <div className="sticky bottom-14 md:bottom-0 -mx-4 flex flex-col gap-3 border-t border-line bg-paper px-4 py-4">
          {estimate && (
            <p aria-live="polite" className="text-sm">
              <span className="font-bold">Video này cần {estimate.credits} credit.</span>{" "}
              <span className="text-ink-soft">Số dư của shop: {estimate.balance.toLocaleString("vi-VN")} credit.</span>
            </p>
          )}
          {reviewOn && <p className="text-sm text-ink-soft">Bạn sẽ duyệt lời trước khi dựng. Credit chỉ trừ khi video làm xong.</p>}
          <ErrorNote>{error}</ErrorNote>
          {!planActive ? (
            <Link href={`/w/${wid}/vi`}
              className="flex h-12 items-center justify-center rounded-md bg-tape px-5 font-bold text-ink">
              Chọn gói để làm video
            </Link>
          ) : estimate && !estimate.enough ? (
            <Link href={`/w/${wid}/vi`}
              className="flex h-12 items-center justify-center rounded-md bg-tape px-5 font-bold text-ink">
              Nạp thêm credit
            </Link>
          ) : (
            <PrimaryButton type="submit" disabled={busy || !estimate}>
              {busy ? "Đang tải clip lên…" : reviewOn ? "Viết kịch bản" : "Tạo video"}
            </PrimaryButton>
          )}
        </div>
      </form>
    </section>
  );
}
