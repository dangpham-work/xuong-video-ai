"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { ErrorNote, PrimaryButton } from "@/components/ui";
import { api, errorText, vnd } from "@/lib/api";

type ReceiptData = {
  number: string; code: string; amount_vnd: number; credits: number; paid_at: string | null; shop_name: string; item: string;
  seller: { seller_name: string; seller_tax_id: string; seller_address: string; support_email: string }; note: string;
};

/** Phiếu thu in được (T6.10). Bấm "In hoặc lưu PDF" dùng hộp in của trình duyệt. */
export function Receipt() {
  const { wid, pid } = useParams<{ wid: string; pid: string }>();
  const [r, setR] = useState<ReceiptData | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<ReceiptData>(`/w/${wid}/payments/${pid}/receipt`).then(setR).catch((err) => setError(errorText(err))); }, [wid, pid]);
  if (!r) return error ? <ErrorNote>{error}</ErrorNote> : <p className="text-ink-soft">Đang tải…</p>;
  const s = r.seller;
  return (
    <article className="mx-auto flex w-full max-w-xl flex-col gap-6 rounded-md bg-white p-6 print:p-0">
      <header className="flex items-start justify-between gap-4">
        <div>
          <p className="font-bold">{s.seller_name}</p>
          {s.seller_tax_id && <p className="text-sm text-ink-soft">Mã số thuế: {s.seller_tax_id}</p>}
          {s.seller_address && <p className="text-sm text-ink-soft">{s.seller_address}</p>}
          {s.support_email && <p className="text-sm text-ink-soft">{s.support_email}</p>}
        </div>
        <div className="text-right">
          <h1 className="text-xl font-bold">Phiếu thu</h1>
          <p className="text-sm text-ink-soft">Số {r.number}</p>
        </div>
      </header>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="text-ink-soft">Shop</dt><dd className="font-medium">{r.shop_name}</dd>
        <dt className="text-ink-soft">Ngày nhận tiền</dt><dd>{r.paid_at ? new Date(r.paid_at).toLocaleString("vi-VN") : ""}</dd>
        <dt className="text-ink-soft">Nội dung</dt><dd>{r.item} ({r.credits} credit)</dd>
        <dt className="text-ink-soft">Mã chuyển khoản</dt><dd>{r.code}</dd>
        <dt className="text-ink-soft">Số tiền</dt><dd className="text-lg font-bold">{vnd(r.amount_vnd)}</dd>
      </dl>
      <p className="border-t border-line pt-4 text-sm text-ink-soft">{r.note}</p>
      <div className="print:hidden"><PrimaryButton onClick={() => window.print()}>In hoặc lưu PDF</PrimaryButton></div>
    </article>
  );
}
