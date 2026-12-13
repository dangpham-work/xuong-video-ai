"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { AdminBusiness, AdminGpu } from "@/components/AdminBusiness";
import { useSession } from "@/components/Session";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { api, ApiError, vnd, type PlanList } from "@/lib/api";

type AdminUser = { id: string; email: string; role: string; locked: boolean;
  workspaces: { id: string; name: string; balance: number }[] };
type Overview = {
  failed_jobs: { id: string; workspace_id: string; workspace_name: string; recipe_id: string; created_at: string }[];
  review_payments: { id: string; workspace_id: string | null; plan_id: string | null; code: string; amount_vnd: number; content: string; created_at: string }[];
};

type Costs = {
  days: number; job_count: number; total: { revenue_vnd: number; cost_vnd: number; margin_vnd: number };
  jobs: { id: string; workspace_name: string; recipe_id: string; status: string; created_at: string;
    revenue_vnd: number; cost_vnd: number; margin_vnd: number }[];
};

const msg = (err: unknown) => (err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
const box = "h-11 rounded-md border-[1.5px] border-line bg-white px-3 outline-none focus:border-ink";

export function Admin() {
  const { me } = useSession();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [costs, setCosts] = useState<Costs | null>(null);
  const [plans, setPlans] = useState<PlanList["plans"]>([]);
  const [error, setError] = useState("");

  const loadOverview = useCallback(() => api<Overview>("/admin/overview").then(setOverview), []);
  useEffect(() => {
    if (me.role !== "admin") return;
    let live = true;
    loadOverview().catch((e) => live && setError(msg(e)));
    api<PlanList>("/plans").then((p) => live && setPlans(p.plans)).catch((e) => live && setError(msg(e)));
    api<Costs>("/admin/costs").then((c) => live && setCosts(c)).catch((e) => live && setError(msg(e)));
    return () => { live = false; };
  }, [me.role, loadOverview]);

  if (me.role !== "admin") {
    return (
      <main className="mx-auto flex max-w-sm flex-col gap-3 p-6">
        <p role="alert" className="font-medium text-fail">Bạn không có quyền vào trang quản trị</p>
        <Link href="/" className="underline underline-offset-4">Về trang shop</Link>
      </main>
    );
  }

  async function search(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const q = String(new FormData(e.currentTarget).get("q") ?? "");
    try {
      setUsers((await api<{ users: AdminUser[] }>(`/admin/users?q=${encodeURIComponent(q)}`)).users);
    } catch (err) { setError(msg(err)); }
  }

  const replaceUser = (u: AdminUser) => setUsers((list) => list?.map((x) => (x.id === u.id ? u : x)) ?? null);

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-8 px-4 py-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Quản trị</h1>
        <Link href="/" className="text-sm underline underline-offset-4">Về trang shop</Link>
      </div>
      <ErrorNote>{error}</ErrorNote>

      <AdminBusiness />
      <AdminGpu />
      {costs && (
        <section className="flex flex-col gap-3">
          <h2 className="font-bold">Lãi gộp {costs.days} ngày qua</h2>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[["Doanh thu", vnd(costs.total.revenue_vnd)], ["Chi phí AI", vnd(costs.total.cost_vnd)],
              ["Lãi gộp", vnd(costs.total.margin_vnd)], ["Số job", String(costs.job_count)]].map(([k, v]) => (
              <div key={k} className="rounded-md bg-white p-4">
                <dt className="text-sm text-ink-soft">{k}</dt><dd className="text-lg font-bold">{v}</dd>
              </div>
            ))}
          </dl>
          <p className="text-sm text-ink-soft">Tính cả credit được tặng. Chưa trừ tiền máy chủ, thuế và phí ngân hàng.</p>
          <ul className="divide-y divide-line border-y border-line text-sm">
            {costs.jobs.slice(0, 10).map((j) => (
              <li key={j.id} className="flex justify-between gap-3 py-2.5">
                <span>{j.workspace_name}<span className="block text-ink-soft">{j.recipe_id}</span></span>
                <span className="text-right">{vnd(j.margin_vnd)}<span className="block text-ink-soft">chi {vnd(j.cost_vnd)}</span></span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="flex flex-col gap-3">
        <h2 className="font-bold">Tài khoản</h2>
        <form onSubmit={search} className="flex gap-2">
          <label htmlFor="q" className="sr-only">Tìm tài khoản theo email</label>
          <input id="q" name="q" type="search" placeholder="Email" className={`${box} min-w-0 flex-1`} />
          <PrimaryButton type="submit">Tìm</PrimaryButton>
        </form>
        {users && users.length === 0 && <p className="text-sm text-ink-soft">Không có tài khoản nào khớp.</p>}
        <ul className="flex flex-col gap-3">
          {users?.map((u) => <UserRow key={u.id} user={u} self={u.id === me.id} onChange={replaceUser} onError={setError} />)}
        </ul>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-bold">Giao dịch chờ đối soát</h2>
        {overview?.review_payments.length === 0 && <p className="text-sm text-ink-soft">Không có giao dịch nào cần xử lý.</p>}
        <ul className="flex flex-col gap-3">
          {overview?.review_payments.map((p) => <ReviewRow key={p.id} pay={p} plans={plans} onDone={loadOverview} onError={setError} />)}
        </ul>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="font-bold">Job lỗi gần đây</h2>
        {overview?.failed_jobs.length === 0 && <p className="text-sm text-ink-soft">Không có job lỗi.</p>}
        <ul className="divide-y divide-line border-y border-line text-sm">
          {overview?.failed_jobs.map((j) => (
            <li key={j.id} className="flex justify-between gap-3 py-2.5">
              <span>{j.workspace_name}<span className="block text-ink-soft">{j.recipe_id}</span></span>
              <span className="text-ink-soft">{new Date(j.created_at).toLocaleString("vi-VN")}</span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}

function UserRow({ user, self, onChange, onError }: {
  user: AdminUser; self: boolean; onChange: (u: AdminUser) => void; onError: (m: string) => void;
}) {
  async function grant(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    try {
      const r = await api<{ workspace_id: string; balance: number }>("/admin/grant", { method: "POST",
        body: JSON.stringify({ workspace_id: f.get("workspace_id"), amount: Number(f.get("amount")), note: f.get("note") }) });
      onChange({ ...user, workspaces: user.workspaces.map((w) => (w.id === r.workspace_id ? { ...w, balance: r.balance } : w)) });
    } catch (err) { onError(msg(err)); }
  }
  async function toggleLock() {
    try {
      const r = await api<{ locked: boolean }>(`/admin/users/${user.id}/lock`, { method: "POST",
        body: JSON.stringify({ locked: !user.locked }) });
      onChange({ ...user, locked: r.locked });
    } catch (err) { onError(msg(err)); }
  }
  const id = `u-${user.id}`;
  return (
    <li className="flex flex-col gap-3 rounded-md bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <span className="break-all font-medium">{user.email}{user.locked && <span className="ml-2 text-sm text-fail">Đang khóa</span>}</span>
        {!self && <QuietButton onClick={toggleLock}>{user.locked ? "Mở khóa" : "Khóa tài khoản"}</QuietButton>}
      </div>
      <ul className="text-sm text-ink-soft">
        {user.workspaces.map((w) => <li key={w.id}>{w.name}: {w.balance} credit</li>)}
      </ul>
      {user.workspaces.length > 0 && (
        <form onSubmit={grant} className="grid grid-cols-2 gap-2 sm:grid-cols-[1fr_8rem_1fr_auto]">
          <select name="workspace_id" aria-label="Shop" className={`${box} col-span-2 sm:col-span-1`}>
            {user.workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
          </select>
          <input id={`${id}-amount`} name="amount" type="number" required aria-label="Số credit" placeholder="Số credit" className={box} />
          <input id={`${id}-note`} name="note" required aria-label="Lý do" placeholder="Lý do" className={box} />
          <button type="submit" className="col-span-2 h-11 rounded-md border-[1.5px] border-ink px-4 text-sm font-bold sm:col-span-1">
            Tặng credit
          </button>
        </form>
      )}
    </li>
  );
}

function ReviewRow({ pay, plans, onDone, onError }: {
  pay: Overview["review_payments"][number]; plans: PlanList["plans"]; onDone: () => Promise<void>; onError: (m: string) => void;
}) {
  async function resolve(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const planId = String(f.get("plan_id") ?? "");
    try {
      await api(`/admin/payments/${pay.id}/resolve`, { method: "POST",
        body: JSON.stringify({ workspace_id: String(f.get("workspace_id")).trim(), 
          ...(planId ? { plan_id: planId } : { credits: Number(f.get("credits")) }) }) });
      await onDone();
    } catch (err) { onError(msg(err)); }
  }
  return (
    <li className="flex flex-col gap-2 rounded-md bg-white p-4 text-sm">
      <p><span className="font-bold">{vnd(pay.amount_vnd)}</span> <span className="text-ink-soft">({pay.code})</span></p>
      {pay.content && <p className="break-all text-ink-soft">Nội dung: {pay.content}</p>}
      <form onSubmit={resolve} className="grid grid-cols-2 gap-2 sm:grid-cols-[1fr_11rem_7rem_auto]">
        <input name="workspace_id" required defaultValue={pay.workspace_id ?? ""} aria-label="Mã shop nhận credit" placeholder="Mã shop (workspace id)" className={`${box} col-span-2 sm:col-span-1`} />
        <select name="plan_id" aria-label="Xử lý thành" key={plans.length} defaultValue={pay.plan_id ?? ""} className={`${box} col-span-2 sm:col-span-1`}>
          <option value="">Nạp lẻ</option>
          {plans.map((p) => <option key={p.id} value={p.id}>Mở {p.name}</option>)}
        </select>
        <input name="credits" type="number" min={1} aria-label="Credit cộng" placeholder="Credit" title="Chỉ dùng khi nạp lẻ; mở gói thì credit lấy theo gói" className={box} />
        <button type="submit" className="h-11 rounded-md border-[1.5px] border-ink px-4 font-bold">Xử lý</button>
      </form>
    </li>
  );
}
