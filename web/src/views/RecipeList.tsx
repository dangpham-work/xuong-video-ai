"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { api, type RecipeSummary } from "@/lib/api";

export function RecipeList() {
  const { wid } = useParams<{ wid: string }>();
  const [recipes, setRecipes] = useState<RecipeSummary[] | null>(null);
  useEffect(() => {
    let live = true;
    api<{ recipes: RecipeSummary[] }>(`/w/${wid}/recipes`).then((r) => live && setRecipes(r.recipes));
    return () => { live = false; };
  }, [wid]);
  return (
    <section className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">Chọn kiểu video</h1>
      {!recipes && <p className="text-ink-soft">Đang tải…</p>}
      <ul className="flex flex-col gap-3">
        {recipes?.map((r) => (
          <li key={r.id}>
            <Link href={`/w/${wid}/tao/${r.id}`}
              className="block rounded-md border-[1.5px] border-line bg-white px-4 py-4 hover:border-ink">
              <span className="block font-bold">{r.title}</span>
              <span className="mt-1 block text-sm text-ink-soft">{r.description}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
