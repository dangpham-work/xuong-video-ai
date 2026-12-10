"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { useSession } from "@/components/Session";
import { api, day, errorText, type PlanList, type Workspace } from "@/lib/api";

const REMIND_DAYS = 5;

/** Tình trạng gói của shop ở trang chủ: xác nhận email để dùng thử, mua gói, hoặc nhắc gia hạn. */
export function PlanNotice({ ws }: { ws: Workspace }) {
  const { me } = useSession();
  const [trial, setTrial] = useState<PlanList["trial"] | null>(null);
  const [sent, setSent] = useState("");
  const canTry = !me.email_verified && ws.plan_id === null;

  useEffect(() => {
    if (!canTry) return;
    let live = true;
    api<PlanList>("/plans").then((p) => live && setTrial(p.trial)).catch(() => undefined);
    return () => { live = false; };
  }, [canTry]);

  async function resend() {
    try {
      await api("/auth/verify/resend", { method: "POST" });
      setSent(`Đã gửi lại thư tới ${me.email}`);
    } catch (err) { setSent(errorText(err)); }
  }

  const wallet = `/w/${ws.id}/vi`;
  const link = "font-bold underline underline-offset-4";
  if (ws.plan_active) {
    const soon = ws.plan_days_left <= REMIND_DAYS;
    return (
      <p className={`rounded-md px-4 py-3 text-sm ${soon ? "bg-tape-wash" : "bg-white text-ink-soft"}`}>
        {ws.plan_name}, dùng đến {day(ws.plan_expires_at!)} (còn {ws.plan_days_left} ngày).{" "}
        {soon && <Link href={wallet} className={link}>{ws.plan_id === "dung_thu" ? "Mua gói" : "Gia hạn"}</Link>}
      </p>
    );
  }
  if (canTry) {
    return (
      <div className="flex flex-col gap-2 rounded-md bg-tape-wash px-4 py-4">
        <p className="font-bold">Xác nhận email để dùng thử miễn phí</p>
        <p className="text-sm">
          Mở thư vừa gửi tới <span className="break-all font-medium">{me.email}</span> và bấm link trong thư.
          {trial && ` Shop được dùng thử ${trial.days} ngày với ${trial.credits} credit.`}
        </p>
        <p className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
          <button onClick={resend} className={link}>Gửi lại thư</button>
          <Link href={wallet} className={link}>Mua gói luôn</Link>
        </p>
        {sent && <p role="status" className="text-sm">{sent}</p>}
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-1 rounded-md bg-tape-wash px-4 py-4">
      <p className="font-bold">{ws.plan_id ? "Gói của shop đã hết hạn" : "Shop chưa có gói"}</p>
      <p className="text-sm">
        {ws.plan_id ? "Video cũ vẫn xem và tải được, credit còn lại giữ nguyên. " : "Mua gói để bắt đầu làm video. "}
        <Link href={wallet} className={link}>{ws.plan_id && ws.plan_id !== "dung_thu" ? "Gia hạn" : "Xem gói"}</Link>
      </p>
    </div>
  );
}
