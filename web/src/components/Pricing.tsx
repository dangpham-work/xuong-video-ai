"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, vnd, type PlanList } from "@/lib/api";

// Video 30 giây của "Bán hàng từ clip thật" theo bảng giá (config/xvai/bang_gia.yaml).
const CREDIT_PER_VIDEO = 5;

/** Bảng giá đọc từ máy chủ, để trang giới thiệu không bao giờ lệch với giá lúc thanh toán. */
export function Pricing() {
  const [offer, setOffer] = useState<PlanList | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    api<PlanList>("/plans").then((r) => live && setOffer(r)).catch(() => live && setFailed(true));
    return () => { live = false; };
  }, []);
  if (failed) return <p className="text-ink-soft">Chưa tải được bảng giá, hãy tải lại trang.</p>;
  if (!offer) return <p className="min-h-64 text-ink-soft">Đang tải bảng giá…</p>;
  const cell = "flex flex-col gap-2 rounded-xl p-6";
  return (
    <ul aria-label="Bảng giá" className="grid gap-4 md:grid-cols-3">
      <li className={`${cell} border-[1.5px] border-line`}>
        <h3 className="font-bold">Dùng thử</h3>
        <p className="text-3xl font-bold">Miễn phí</p>
        <p className="flex-1 text-ink-soft">{offer.trial.days} ngày, {offer.trial.credits} credit, khoảng {Math.floor(offer.trial.credits / CREDIT_PER_VIDEO)} video. Mỗi hộp thư một lần.</p>
        <Link href="/dang-ky" className="mt-3 flex h-12 items-center justify-center rounded-md border-[1.5px] border-ink font-bold">Dùng thử</Link>
      </li>
      {offer.plans.map((p) => (
        <li key={p.id} className={`${cell} border-2 border-ink`}>
          <h3 className="font-bold">{p.name}</h3>
          <p><span className="text-3xl font-bold">{vnd(p.amount_vnd)}</span> <span className="text-ink-soft">/ {offer.plan_days} ngày</span></p>
          <p className="flex-1 text-ink-soft">
            Kèm {p.credits} credit, khoảng {Math.floor(p.credits / CREDIT_PER_VIDEO)} video 30 giây. Hết thì nạp thêm.
            {p.own_ai_key ? " Viết kịch bản bằng khóa Gemini hoặc OpenAI của bạn." : " Xưởng lo phần AI, bạn không cần khóa gì."}
          </p>
          <Link href="/dang-ky?mua=1" aria-label={`Mua ${p.name}`} className="mt-3 flex h-12 items-center justify-center rounded-md bg-tape font-bold active:bg-tape-deep">Mua gói</Link>
        </li>
      ))}
    </ul>
  );
}
