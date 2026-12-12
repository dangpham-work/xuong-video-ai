"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ErrorNote, QuietButton } from "@/components/ui";
import { api, errorText, type FormTemplate, type RecipeSummary } from "@/lib/api";

export function RecipeList() {
  const { wid } = useParams<{ wid: string }>();
  const [recipes, setRecipes] = useState<RecipeSummary[] | null>(null);
  const [saved, setSaved] = useState<FormTemplate[]>([]);
  const [error, setError] = useState("");

  const loadSaved = useCallback(() => api<{ templates: FormTemplate[] }>(`/w/${wid}/templates`)
    .then((r) => setSaved(r.templates)).catch(() => undefined), [wid]);

  useEffect(() => {
    let live = true;
    api<{ recipes: RecipeSummary[] }>(`/w/${wid}/recipes`).then((r) => live && setRecipes(r.recipes));
    void loadSaved();
    return () => { live = false; };
  }, [wid, loadSaved]);

  async function remove(id: string) {
    setError("");
    try {
      await api(`/w/${wid}/templates/${id}`, { method: "DELETE" });
      await loadSaved();
    } catch (err) {
      setError(errorText(err));
    }
  }

  return (
    <section className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">Bạn muốn làm loại video nào?</h1>
        <p className="mt-1 text-ink-soft">Chọn một loại để bắt đầu. Các ô nhập sẽ đổi theo loại bạn chọn.</p>
      </div>
      {saved.length > 0 && (
        <section aria-label="Dùng lại mẫu đã lưu" className="flex flex-col gap-2">
          <h2 className="font-bold">Dùng lại mẫu đã lưu</h2>
          <ErrorNote>{error}</ErrorNote>
          <ul className="flex flex-col gap-2">
            {saved.map((t) => (
              <li key={t.id} className="flex items-center gap-2 rounded-md bg-tape-wash px-3 py-2">
                <Link href={`/w/${wid}/tao/${t.recipe_id}?mau=${t.id}`} className="min-w-0 flex-1">
                  <span className="block truncate font-medium">{t.name}</span>
                  <span className="block text-sm text-ink-soft">{t.recipe_title}</span>
                </Link>
                <QuietButton aria-label={`Xóa mẫu ${t.name}`} onClick={() => remove(t.id)}>Xóa</QuietButton>
              </li>
            ))}
          </ul>
        </section>
      )}
      {!recipes && <p className="text-ink-soft">Đang tải…</p>}
      <ul className="grid gap-3 sm:grid-cols-2">
        {recipes?.map((r) => (
          <li key={r.id}>
            <Link href={`/w/${wid}/tao/${r.id}`}
              className="block h-full rounded-md border-[1.5px] border-line bg-white px-4 py-4 hover:border-ink">
              <span className="block font-bold">{r.title}</span>
              <span className="mt-1 block text-sm text-ink-soft">{r.description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
