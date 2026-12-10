import Link from "next/link";

import { LEGAL } from "@/lib/legal";

type Section = { title: string; items: string[] };

/** Trang văn bản pháp lý: tiêu đề, các mục gạch đầu dòng, thông tin liên hệ. */
export function LegalPage({ title, intro, sections }: { title: string; intro: string; sections: Section[] }) {
  return (
    <main className="mx-auto max-w-2xl px-5 py-10">
      <Link href="/" className="mb-6 inline-block -rotate-2 bg-tape px-2 py-0.5 text-sm font-bold">Xưởng Video AI</Link>
      <h1 className="text-3xl font-bold leading-tight">{title}</h1>
      <p className="mt-2 text-sm text-ink-soft">Cập nhật ngày {LEGAL.updated}</p>
      <p className="mt-4">{intro}</p>
      {sections.map((s, i) => (
        <section key={s.title} className="mt-8">
          <h2 className="text-lg font-bold">{i + 1}. {s.title}</h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5">
            {s.items.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ))}
      <section className="mt-8 border-t border-line pt-6 text-sm text-ink-soft">
        <p>Đơn vị cung cấp dịch vụ: {LEGAL.owner}. Mã số thuế: {LEGAL.taxCode}.</p>
        <p>Địa chỉ: {LEGAL.address}. Liên hệ: {LEGAL.email}, {LEGAL.phone}.</p>
      </section>
    </main>
  );
}
