"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";

/** Tab của mục nhà phát triển: Khóa API, Webhook, và link sang trang Tài liệu API công khai. */
export function DevTabs() {
  const { wid } = useParams<{ wid: string }>();
  const path = usePathname();
  const tabs = [[`/w/${wid}/api`, "Khóa API"], [`/w/${wid}/webhook`, "Webhook"]] as const;
  return (
    <nav aria-label="Nhà phát triển" className="flex items-center gap-6 border-b border-line text-sm">
      {tabs.map(([href, label]) => {
        const active = path === href;
        return (
          <Link key={href} href={href} aria-current={active ? "page" : undefined}
            className={`-mb-px border-b-2 py-2.5 ${active ? "border-tape font-bold text-ink" : "border-transparent font-medium text-ink-soft"}`}>
            {label}
          </Link>
        );
      })}
      <Link href="/api-docs" className="ml-auto py-2.5 font-medium text-ink-soft underline-offset-4 hover:underline">Tài liệu API →</Link>
    </nav>
  );
}
