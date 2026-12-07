"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { api, ApiError, type Me } from "@/lib/api";

type SessionValue = { me: Me; reload: () => Promise<void> };
const SessionContext = createContext<SessionValue | null>(null);

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession ngoài SessionProvider");
  return value;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const fetchMe = useCallback(() => api<Me>("/auth/me").catch((err) => {
    if (err instanceof ApiError && err.status === 401) router.replace("/dang-nhap");
    else throw err;
    return null;
  }), [router]);
  const reload = useCallback(async () => { setMe(await fetchMe()); }, [fetchMe]);
  useEffect(() => {
    let live = true;
    fetchMe().then((value) => { if (live) setMe(value); });
    return () => { live = false; };
  }, [fetchMe]);
  if (!me) return <p className="p-6 text-ink-soft">Đang mở…</p>;
  return <SessionContext.Provider value={{ me, reload }}>{children}</SessionContext.Provider>;
}
