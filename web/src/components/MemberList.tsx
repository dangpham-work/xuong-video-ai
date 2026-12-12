"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useSession } from "@/components/Session";
import { ErrorNote, PrimaryButton, QuietButton } from "@/components/ui";
import { api, errorText, type MemberRole, type Members } from "@/lib/api";

const box = "h-12 rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink";

/** Thành viên và vai trò (Figma khung 12). Chỉ chủ shop mời, đổi vai trò, gỡ người. */
export function MemberList() {
  const { wid } = useParams<{ wid: string }>();
  const { me } = useSession();
  const [data, setData] = useState<Members | null>(null);
  const [error, setError] = useState("");
  const [sent, setSent] = useState("");
  const load = useCallback(() => api<Members>(`/w/${wid}/members`).then(setData), [wid]);
  useEffect(() => { load().catch(() => setError("Không tải được danh sách thành viên")); }, [load]);

  const myRole = data?.members.find((m) => m.email === me?.email)?.role;
  const owner = myRole === "owner";

  async function act(fn: () => Promise<unknown>) {
    setError("");
    try {
      await fn();
      await load();
    } catch (err) {
      setError(errorText(err));
    }
  }

  async function invite(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    setSent("");
    await act(async () => {
      await api(`/w/${wid}/invites`, { method: "POST", body: JSON.stringify(body) });
      setSent(`Đã gửi lời mời tới ${String(body.email)}.`);
      form.reset();
    });
  }

  if (!data) return error ? <ErrorNote>{error}</ErrorNote> : null;
  const roles = data.roles;
  return (
    <section aria-label="Thành viên" className="flex flex-col gap-3">
      <h2 className="font-bold">Thành viên</h2>
      {myRole === "viewer" && <p className="text-sm text-ink-soft">Bạn có quyền chỉ xem và tải video của shop này.</p>}
      <ul className="divide-y divide-line border-y border-line">
        {data.members.map((m) => (
          <li key={m.user_id} className="flex flex-wrap items-center gap-2 py-3">
            <span className="min-w-0 flex-1 truncate">{m.email}{m.email === me?.email && " (bạn)"}</span>
            {owner && m.role !== "owner" ? (
              <>
                <select aria-label={`Vai trò của ${m.email}`} value={m.role} className={`${box} h-10 text-sm`}
                  onChange={(e) => act(() => api(`/w/${wid}/members/${m.user_id}`, { method: "PATCH", body: JSON.stringify({ role: e.target.value }) }))}>
                  {(["member", "viewer"] as MemberRole[]).map((r) => <option key={r} value={r}>{roles[r]}</option>)}
                </select>
                <QuietButton aria-label={`Gỡ ${m.email}`} onClick={() => act(() => api(`/w/${wid}/members/${m.user_id}`, { method: "DELETE" }))}>Gỡ</QuietButton>
              </>
            ) : <span className="text-sm text-ink-soft">{roles[m.role]}</span>}
          </li>
        ))}
        {data.invites.map((i) => (
          <li key={i.id} className="flex flex-wrap items-center gap-2 py-3">
            <span className="min-w-0 flex-1 truncate text-ink-soft">{i.email}</span>
            <span className="text-sm text-ink-soft">Chờ nhận lời mời · {roles[i.role]}</span>
            {owner && <QuietButton aria-label={`Hủy lời mời ${i.email}`} onClick={() => act(() => api(`/w/${wid}/invites/${i.id}`, { method: "DELETE" }))}>Hủy</QuietButton>}
          </li>
        ))}
      </ul>
      <ErrorNote>{error}</ErrorNote>
      {owner && (
        <form onSubmit={invite} className="flex flex-col gap-2 sm:flex-row">
          <label className="sr-only" htmlFor="invite-email">Email người được mời</label>
          <input id="invite-email" name="email" type="email" required placeholder="email@shop.vn" className={`${box} min-w-0 flex-1`} />
          <label className="sr-only" htmlFor="invite-role">Vai trò</label>
          <select id="invite-role" name="role" defaultValue="member" className={box}>
            <option value="member">{roles.member}</option>
            <option value="viewer">{roles.viewer}</option>
          </select>
          <PrimaryButton type="submit">Mời qua email</PrimaryButton>
        </form>
      )}
      {sent && <p role="status" className="text-sm text-done">{sent}</p>}
    </section>
  );
}
