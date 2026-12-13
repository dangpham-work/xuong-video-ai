"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { ErrorNote, Field, PrimaryButton } from "@/components/ui";
import { api, ApiError, errorText, INVITE_KEY } from "@/lib/api";

// Mã nằm sau dấu # của link trong thư, nên không tới máy chủ web hay log.
const tokenFromLink = () => new URLSearchParams(window.location.hash.slice(1)).get("ma") ?? "";
const link = "font-medium text-ink underline underline-offset-4";

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-6 px-5 py-10">
      <div>
        <Link href="/" className="mb-6 inline-block -rotate-2 bg-tape px-2 py-0.5 text-sm font-bold">Xưởng Video AI</Link>
        <h1 className="text-3xl font-bold leading-tight">{title}</h1>
      </div>
      {children}
    </main>
  );
}

/** Gửi một yêu cầu: giữ trạng thái đang gửi, lỗi và kết quả. */
function useSend<T>(path: string) {
  const [state, setState] = useState<{ busy: boolean; error: string; done: T | true | null }>({ busy: false, error: "", done: null });
  async function send(body: object) {
    setState({ busy: true, error: "", done: null });
    try {
      const done = await api<T>(path, { method: "POST", body: JSON.stringify(body) });
      setState({ busy: false, error: "", done: done ?? true });
    } catch (err) { setState({ busy: false, error: errorText(err), done: null }); }
  }
  return { ...state, send };
}

export function ForgotPassword() {
  const { busy, error, done, send } = useSend<{ sent: boolean }>("/auth/forgot");
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void send({ email: new FormData(e.currentTarget).get("email") });
  }
  return (
    <Card title="Quên mật khẩu">
      {done ? (
        <p role="status">Nếu email này có tài khoản, thư đặt lại mật khẩu đang trên đường tới. Hãy xem cả hộp thư rác.</p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label="Email" name="email" type="email" autoComplete="email" required />
          <ErrorNote>{error}</ErrorNote>
          <PrimaryButton type="submit" disabled={busy}>Gửi link đặt lại</PrimaryButton>
        </form>
      )}
      <Link className={`${link} self-start text-sm`} href="/dang-nhap">Về trang đăng nhập</Link>
    </Card>
  );
}

export function ResetPassword() {
  const { busy, error, done, send } = useSend<undefined>("/auth/reset");
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void send({ token: tokenFromLink(), password: new FormData(e.currentTarget).get("password") });
  }
  return (
    <Card title="Đặt mật khẩu mới">
      {done ? (
        <p role="status">Đã đổi mật khẩu và đăng xuất mọi thiết bị. <Link className={link} href="/dang-nhap">Đăng nhập</Link></p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <Field label="Mật khẩu mới" name="password" type="password" autoComplete="new-password" required hint="Ít nhất 10 ký tự" />
          <ErrorNote>{error}</ErrorNote>
          <PrimaryButton type="submit" disabled={busy}>Đổi mật khẩu</PrimaryButton>
          {error && <Link className={`${link} text-sm`} href="/quen-mat-khau">Lấy link mới</Link>}
        </form>
      )}
    </Card>
  );
}

/** Cần bấm nút chứ không tự xác nhận khi mở trang: bộ quét thư của nhà mạng hay mở sẵn link trong thư. */
export function VerifyEmail() {
  const { busy, error, done, send } = useSend<{ trial: boolean }>("/auth/verify");
  return (
    <Card title="Xác nhận email">
      {done ? (
        <>
          <p role="status">
            {done !== true && done.trial ? "Đã xác nhận. Gói dùng thử của shop đã mở."
              : "Đã xác nhận email. Hộp thư này không có thêm lượt dùng thử, bạn có thể mua gói để làm video."}
          </p>
          <Link className="flex h-12 items-center justify-center rounded-md bg-tape px-5 font-bold" href="/">Vào xưởng</Link>
        </>
      ) : (
        <>
          <p className="text-ink-soft">Bấm nút để xác nhận email này là của bạn.</p>
          <ErrorNote>{error}</ErrorNote>
          <PrimaryButton onClick={() => send({ token: tokenFromLink() })} disabled={busy}>Xác nhận email</PrimaryButton>
          {error && <p className="text-sm text-ink-soft">Đăng nhập rồi bấm &quot;Gửi lại thư&quot; để lấy link mới. <Link className={link} href="/dang-nhap">Đăng nhập</Link></p>}
        </>
      )}
    </Card>
  );
}

/** Nhận lời mời vào shop (T6.9). Chưa đăng nhập thì giữ mã trong tab rồi mời đăng nhập đúng email. */
export function AcceptInvite() {
  const [state, setState] = useState<{ status: "busy" | "login" | "error"; error?: string }>({ status: "busy" });
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const token = tokenFromLink() || sessionStorage.getItem(INVITE_KEY) || "";
    if (window.location.hash) history.replaceState(null, "", window.location.pathname);
    (token ? api<{ workspace_id: string }>("/invites/accept", { method: "POST", body: JSON.stringify({ token }) })
      : Promise.reject(new ApiError(0, "Link mời thiếu mã. Hãy mở lại link trong thư.")))
      .then((r) => { sessionStorage.removeItem(INVITE_KEY); window.location.replace(`/w/${r.workspace_id}`); })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          sessionStorage.setItem(INVITE_KEY, token);
          setState({ status: "login" });
        } else {
          sessionStorage.removeItem(INVITE_KEY);
          setState({ status: "error", error: errorText(err) });
        }
      });
  }, []);
  return (
    <Card title="Lời mời vào shop">
      {state.status === "busy" && <p className="text-ink-soft">Đang nhận lời mời…</p>}
      {state.status === "login" && (
        <>
          <p>Đăng nhập, hoặc tạo tài khoản, bằng đúng email nhận lời mời. Xong bạn vào thẳng shop.</p>
          <div className="flex gap-4">
            <Link className={link} href="/dang-nhap">Đăng nhập</Link>
            <Link className={link} href="/dang-ky">Tạo tài khoản</Link>
          </div>
        </>
      )}
      {state.status === "error" && <ErrorNote>{state.error}</ErrorNote>}
    </Card>
  );
}
