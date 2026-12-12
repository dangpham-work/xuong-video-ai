"use client";

import { useState } from "react";

/** Khối mã nền tối có nút Chép (Figma: component "Khối code"). */
export function CodeBlock({ title, code, wrap = false }: { title: string; code: string; wrap?: boolean }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <figure className="flex min-w-0 flex-col gap-3 rounded-md bg-ink-2 px-4 pb-4 pt-3 text-paper">
      <figcaption className="flex items-center justify-between gap-3 text-sm font-medium text-ink-mute">
        <span>{title}</span>
        <button type="button" onClick={copy} aria-label={`Chép ${title}`}
          className="rounded px-2 py-1 hover:bg-ink hover:text-paper">{copied ? "Đã chép" : "Chép"}</button>
      </figcaption>
      <pre className={`font-mono text-[13px] leading-relaxed ${wrap ? "whitespace-pre-wrap break-words" : "overflow-x-auto"}`}><code>{code}</code></pre>
    </figure>
  );
}

export function Method({ m }: { m: string }) {
  return <span className="inline-block w-12 rounded bg-tape-wash py-0.5 text-center font-mono text-xs font-bold text-tape-deep">{m}</span>;
}
