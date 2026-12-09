// Gọi API của Xưởng (cùng origin, qua rewrites). Lỗi trả về luôn có câu tiếng Việt cho người dùng.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const FALLBACK: Record<number, string> = {
  401: "Bạn cần đăng nhập lại",
  402: "Không đủ credit",
  404: "Không tìm thấy",
  422: "Thông tin chưa hợp lệ, hãy kiểm tra lại",
  503: "Máy chủ đang bảo trì, hãy thử lại sau",
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && typeof init.body === "string") headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(`/api/app${path}`, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ, hãy kiểm tra mạng");
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const message = typeof detail === "string" ? detail : FALLBACK[res.status] ?? "Có lỗi xảy ra, hãy thử lại";
    throw new ApiError(res.status, message);
  }
  return data as T;
}

export type Workspace = { id: string; name: string; plan: string; role: string; balance: number };
export type Me = { id: string; email: string; role: string; workspaces: Workspace[] };
