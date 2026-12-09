"use client";

import { useParams } from "next/navigation";
import QRCode from "qrcode";
import { useCallback, useEffect, useState } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, QuietButton } from "@/components/ui";
import { api, ApiError, vnd, type LedgerRow, type Package, type Topup } from "@/lib/api";

const KIND: Record<string, string> = {
  topup: "Nạp tiền", grant: "Quản trị viên điều chỉnh", hold: "Giữ cho video", capture: "Trừ cho video", release: "Hoàn credit",
};
const POLL_MS = 3000;

export function Wallet() {
  const { wid } = useParams<{ wid: string }>();
  const { reload } = useSession();
  const [balance, setBalance] = useState<number | null>(null);
  const [ledger, setLedger] = useState<LedgerRow[]>([]);
  const [packages, setPackages] = useState<Package[]>([]);
  const [topup, setTopup] = useState<Topup | null>(null);
  const [qr, setQr] = useState("");
  const [error, setError] = useState("");

  const loadWallet = useCallback(() => api<{ balance: number; ledger: LedgerRow[] }>(`/w/${wid}/wallet`)
    .then((w) => { setBalance(w.balance); setLedger(w.ledger); }), [wid]);

  useEffect(() => {
    let live = true;
    api<{ packages: Package[] }>("/topup-packages").then((r) => live && setPackages(r.packages));
    loadWallet().catch(() => live && setError("Không tải được ví"));
    return () => { live = false; };
  }, [loadWallet]);

  // Chờ tiền về: hỏi trạng thái lệnh nạp mỗi 3 giây tới khi webhook báo đã nhận.
  useEffect(() => {
    if (!topup || topup.status !== "pending") return;
    const t = setInterval(() => {
      api<Topup>(`/w/${wid}/topups/${topup.id}`).then((next) => {
        if (next.status === "pending") return;
        setTopup((cur) => (cur ? { ...cur, status: next.status } : cur));
        void loadWallet();
        void reload();
      }).catch(() => undefined);
    }, POLL_MS);
    return () => clearInterval(t);
  }, [topup, wid, loadWallet, reload]);

  async function start(pkg: Package) {
    setError("");
    try {
      const t = await api<Topup>(`/w/${wid}/topups`, { method: "POST", body: JSON.stringify({ package_id: pkg.id }) });
      setQr(t.qr_payload ? await QRCode.toDataURL(t.qr_payload, { margin: 1, width: 480, color: { dark: "#1D2733" } }) : "");
      setTopup(t);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Không tạo được lệnh nạp");
    }
  }

  return (
    <section className="flex flex-col gap-6">
      <div className="flex items-end justify-between gap-4">
        <h1 className="text-2xl font-bold">Ví credit</h1>
        <p className="text-ink-soft"><span data-testid="so-du" className="text-2xl font-bold text-ink">{balance ?? "…"}</span> credit</p>
      </div>
      <ErrorNote>{error}</ErrorNote>

      {!topup && (
        <div className="flex flex-col gap-3">
          <h2 className="font-bold">Chọn gói nạp</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {packages.map((p) => (
              <button key={p.id} onClick={() => start(p)}
                className="flex items-baseline justify-between rounded-md border-[1.5px] border-line bg-white px-4 py-4 text-left hover:border-ink sm:flex-col sm:gap-1">
                <span className="text-lg font-bold">{vnd(p.amount_vnd)}</span>
                <span className="text-ink-soft">{p.credits} credit</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {topup && (
        <div className="flex flex-col gap-4 rounded-md bg-white p-4">
          {topup.status === "paid" ? (
            <p role="status" className="text-lg font-bold text-done">Đã nhận {topup.credits} credit</p>
          ) : topup.status === "pending" ? (
            <>
              <p className="text-sm text-ink-soft">
                Quét mã bằng app ngân hàng. Giữ nguyên nội dung chuyển khoản để credit tự cộng.
              </p>
              {/* eslint-disable-next-line @next/next/no-img-element -- data URL sinh tại trình duyệt, không qua tối ưu ảnh */}
              {qr && <img src={qr} alt="Mã QR chuyển khoản" className="mx-auto w-full max-w-64" />}
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
                <dt className="text-ink-soft">Số tiền</dt><dd className="font-bold">{vnd(topup.amount_vnd)}</dd>
                <dt className="text-ink-soft">Nội dung</dt>
                <dd><span data-testid="ma-nap" className="bg-tape px-1.5 py-0.5 font-bold tracking-wider">{topup.code}</span></dd>
                {topup.bank && <>
                  <dt className="text-ink-soft">Tài khoản</dt><dd className="font-medium">{topup.bank.account}</dd>
                  <dt className="text-ink-soft">Chủ tài khoản</dt><dd>{topup.bank.name}</dd>
                </>}
              </dl>
              <p aria-live="polite" className="text-sm text-ink-soft">Đang chờ tiền về… Trang tự cập nhật khi ngân hàng báo.</p>
            </>
          ) : (
            <p className="text-fail">
              {topup.status === "expired" ? "Lệnh nạp đã hết hạn, hãy tạo lệnh mới."
                : "Giao dịch cần quản trị viên đối soát. Credit sẽ được cộng sau khi kiểm tra."}
            </p>
          )}
          <QuietButton onClick={() => setTopup(null)}>{topup.status === "pending" ? "Chọn gói khác" : "Nạp thêm"}</QuietButton>
        </div>
      )}

      <div className="flex flex-col gap-2">
        <h2 className="font-bold">Lịch sử</h2>
        {ledger.length === 0 && <p className="text-sm text-ink-soft">Chưa có giao dịch nào.</p>}
        <ul aria-label="Lịch sử credit" className="divide-y divide-line border-y border-line">
          {ledger.map((r, i) => (
            <li key={i} className="flex items-center justify-between gap-3 py-2.5 text-sm">
              <span>
                {KIND[r.kind] ?? r.kind}
                <span className="block text-ink-soft">{new Date(r.created_at).toLocaleString("vi-VN")}</span>
              </span>
              <span className={`font-bold ${r.delta > 0 ? "text-done" : ""}`}>{r.delta > 0 ? `+${r.delta}` : r.delta}</span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
