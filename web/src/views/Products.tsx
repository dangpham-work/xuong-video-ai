"use client";

import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { ErrorNote, Field, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, type Product, type ProductList } from "@/lib/api";

const area = "w-full rounded-md border-[1.5px] border-line bg-white px-3 py-2 text-base outline-none focus:border-ink";

function imageUrl(wid: string, p: Product, name: string) {
  return `/api/app/w/${wid}/products/${p.id}/images/${name}`;
}

function messageOf(err: unknown, fallback: string) {
  return err instanceof ApiError ? err.message : fallback;
}

/** Sửa một sản phẩm. Sản phẩm mới: lưu chữ trước, rồi mới thêm ảnh. */
function Editor({ wid, product, limits, onSaved, onClose }: {
  wid: string; product: Product | null; limits: ProductList["limits"];
  onSaved: (p: Product) => void; onClose: () => void;
}) {
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [imgBusy, setImgBusy] = useState(false);

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError("");
    setErrors({});
    setStatus("");
    try {
      const saved = await api<Product>(product ? `/w/${wid}/products/${product.id}` : `/w/${wid}/products`,
        { method: product ? "PUT" : "POST", body: JSON.stringify(data) });
      onSaved(saved);
      setStatus(product ? "Đã lưu sản phẩm." : "Đã lưu. Thêm ảnh sản phẩm bên dưới.");
    } catch (err) {
      const fields = (err as ApiError).data && ((err as ApiError).data as { errors?: Record<string, string> }).errors;
      if (fields) setErrors(fields as Record<string, string>);
      setError(messageOf(err, "Có lỗi xảy ra, hãy thử lại"));
    } finally {
      setBusy(false);
    }
  }

  async function addImages(files: FileList | null) {
    if (!product || !files?.length) return;
    setImgBusy(true);
    setError("");
    let current = product;
    try {
      for (const file of Array.from(files).slice(0, limits.max_images - product.images.length)) {
        const body = new FormData();
        body.set("file", file);
        current = await api<Product>(`/w/${wid}/products/${product.id}/images`, { method: "POST", body });
        onSaved(current);
      }
    } catch (err) {
      setError(messageOf(err, "Không tải được ảnh"));
    } finally {
      setImgBusy(false);
    }
  }

  async function removeImage(name: string) {
    if (!product) return;
    setError("");
    try {
      await api(`/w/${wid}/products/${product.id}/images/${name}`, { method: "DELETE" });
      onSaved({ ...product, images: product.images.filter((x) => x !== name) });
    } catch (err) {
      setError(messageOf(err, "Không xóa được ảnh"));
    }
  }

  const full = product ? product.images.length >= limits.max_images : false;
  return (
    <div className="flex flex-col gap-4 rounded-md border-[1.5px] border-line bg-white p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-bold">{product ? "Sửa sản phẩm" : "Sản phẩm mới"}</h2>
        <QuietButton type="button" onClick={onClose}>Đóng</QuietButton>
      </div>
      <form onSubmit={save} className="flex flex-col gap-4" noValidate>
        <Field label="Tên sản phẩm" name="name" required maxLength={limits.name_max} defaultValue={product?.name ?? ""} />
        {errors.name && <p className="text-sm text-fail">{errors.name}</p>}
        <Field label="Giá bán & khuyến mãi" name="price" maxLength={limits.price_max} defaultValue={product?.price ?? ""}
          placeholder="Ví dụ: 159k, mua 2 tặng 1" />
        {errors.price && <p className="text-sm text-fail">{errors.price}</p>}
        <div className="flex flex-col gap-1.5">
          <label htmlFor="highlights" className="text-sm font-medium">Điểm nổi bật (mỗi dòng một ý)</label>
          <textarea id="highlights" name="highlights" rows={4} maxLength={limits.highlights_max}
            defaultValue={product?.highlights ?? ""} className={area} />
          {errors.highlights && <p className="text-sm text-fail">{errors.highlights}</p>}
        </div>
        <PrimaryButton type="submit" disabled={busy}>{busy ? "Đang lưu…" : "Lưu sản phẩm"}</PrimaryButton>
      </form>

      <div className="flex flex-col gap-2">
        <h3 className="text-sm font-bold">Ảnh sản phẩm ({product?.images.length ?? 0}/{limits.max_images})</h3>
        {!product ? (
          <p className="text-sm text-ink-soft">Lưu sản phẩm trước, rồi thêm ảnh.</p>
        ) : (
          <>
            <p className="text-sm text-ink-soft">PNG, JPG hoặc WEBP, mỗi ảnh tối đa {limits.image_max_mb} MB. Khi tạo video, ảnh này được dùng nếu bạn không tải ảnh khác.</p>
            <ul className="flex flex-wrap gap-2">
              {product.images.map((name, i) => (
                <li key={name} className="relative">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={imageUrl(wid, product, name)} alt={`Ảnh ${i + 1}`} className="size-20 rounded-md bg-paper object-cover" />
                  <button type="button" onClick={() => removeImage(name)} aria-label={`Xóa ảnh ${i + 1}`}
                    className="absolute -right-2 -top-2 flex size-7 items-center justify-center rounded-full bg-ink text-sm text-white">×</button>
                </li>
              ))}
            </ul>
            {!full && (
              <label className="w-fit cursor-pointer rounded-md border-[1.5px] border-ink px-3 py-2 text-sm font-bold">
                {imgBusy ? "Đang tải…" : "Thêm ảnh"}
                <input type="file" multiple accept="image/png,image/jpeg,image/webp" className="sr-only" aria-label="File ảnh sản phẩm"
                  disabled={imgBusy} onChange={(e) => { addImages(e.target.files); e.target.value = ""; }} />
              </label>
            )}
          </>
        )}
      </div>
      <ErrorNote>{error}</ErrorNote>
      {status && <p role="status" className="text-sm font-medium text-done">{status}</p>}
    </div>
  );
}

export function Products() {
  const { wid } = useParams<{ wid: string }>();
  const [list, setList] = useState<ProductList | null>(null);
  // Mỗi lần bấm Thêm/Sửa là một lần mở mới (n tăng); lưu sản phẩm mới chỉ đổi id, giữ nguyên Editor.
  const [editing, setEditing] = useState<{ id: string | null; n: number } | null>(null);
  const open = (id: string | null) => setEditing((e) => ({ id, n: (e?.n ?? 0) + 1 }));
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    api<ProductList>(`/w/${wid}/products`).then((l) => live && setList(l))
      .catch(() => live && setError("Không tải được danh sách sản phẩm"));
    return () => { live = false; };
  }, [wid]);

  function upsert(p: Product) {
    setList((l) => l && ({ ...l, products: l.products.some((x) => x.id === p.id)
      ? l.products.map((x) => (x.id === p.id ? p : x)) : [p, ...l.products] }));
    setEditing((e) => e && { ...e, id: p.id });
  }

  async function remove(p: Product) {
    if (!window.confirm(`Xóa "${p.name}"? Video đã tạo từ sản phẩm này vẫn giữ nguyên.`)) return;
    setError("");
    try {
      await api(`/w/${wid}/products/${p.id}`, { method: "DELETE" });
      setList((l) => l && ({ ...l, products: l.products.filter((x) => x.id !== p.id) }));
      if (editing?.id === p.id) setEditing(null);
    } catch (err) {
      setError(messageOf(err, "Không xóa được sản phẩm"));
    }
  }

  if (!list) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const current = editing?.id ? list.products.find((p) => p.id === editing.id) ?? null : null;

  return (
    <section className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold leading-tight">Sản phẩm</h1>
          <p className="mt-1 text-ink-soft">Lưu một lần, lúc tạo video chỉ cần chọn. Tên, giá, điểm nổi bật và ảnh tự điền vào form.</p>
        </div>
        {!(editing && !editing.id) && list.products.length < list.limits.max_products && (
          <PrimaryButton type="button" onClick={() => open(null)}>Thêm sản phẩm</PrimaryButton>
        )}
      </div>

      {editing && (
        <Editor key={editing.n} wid={wid} product={current} limits={list.limits}
          onSaved={upsert} onClose={() => setEditing(null)} />
      )}
      <ErrorNote>{error}</ErrorNote>

      {list.products.length === 0 ? (
        editing ? null : <p className="text-ink-soft">Shop chưa có sản phẩm nào.</p>
      ) : (
        <ul aria-label="Danh sách sản phẩm" className="grid gap-3 md:grid-cols-2">
          {list.products.map((p) => (
            <li key={p.id} className="flex gap-3 rounded-md border-[1.5px] border-line bg-white p-3">
              {p.images[0] ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={imageUrl(wid, p, p.images[0])} alt="" className="size-16 shrink-0 rounded-md bg-paper object-cover" />
              ) : <div aria-hidden className="size-16 shrink-0 rounded-md bg-paper" />}
              <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                <p className="truncate font-bold">{p.name}</p>
                {p.price && <p className="truncate text-sm">{p.price}</p>}
                <p className="text-sm text-ink-soft">{p.images.length} ảnh</p>
                <div className="-ml-3 flex gap-1">
                  <QuietButton type="button" onClick={() => open(p.id)} aria-label={`Sửa ${p.name}`}>Sửa</QuietButton>
                  <QuietButton type="button" onClick={() => remove(p)} aria-label={`Xóa ${p.name}`}>Xóa</QuietButton>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
