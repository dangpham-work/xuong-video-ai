// Gọi API của Xưởng (cùng origin, qua rewrites). Lỗi trả về luôn có câu tiếng Việt cho người dùng.

export class ApiError extends Error {
  constructor(public status: number, message: string, public data: unknown = null) {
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
    throw new ApiError(res.status, message, data);
  }
  return data as T;
}

export type Workspace = { id: string; name: string; plan: string; role: string; balance: number;
  plan_id: string | null; plan_name: string | null; plan_active: boolean; plan_expires_at: string | null; plan_days_left: number };
export type Me = { id: string; email: string; role: string; email_verified: boolean; workspaces: Workspace[] };

export type RecipeSummary = { id: string; title: string; description: string };
export type RecipeInput = {
  key: string; label: string; type: "text" | "textarea" | "number" | "checkbox" | "select" | "files";
  required: boolean; default: unknown; options: string[] | null; min: number | null; max: number | null;
};
export type Recipe = RecipeSummary & { inputs: RecipeInput[]; steps: { id: string; use: string }[] };
export type Estimate = { credits: number; balance: number; enough: boolean };
export type StationStatus = "pending" | "running" | "done" | "skipped" | "failed";
export type Station = { status: StationStatus; error?: string | null; notes?: string[]; started_at?: string | null; ended_at?: string | null; fallback?: string | null };
export type JobDetail = {
  status: string; job_id: string; recipe_id: string; stations: Record<string, Station>;
  data: { export?: { files: string[] } } & Record<string, unknown>;
  cancelled?: boolean; inputs?: Record<string, unknown>; created_at?: string; expires_at?: string;
};
export type JobRow = {
  id: string; recipe_id: string; recipe_title: string; status: string; created_at: string; finished_at: string | null;
  title: string; price: string | null; progress: { done: number; total: number; current: string | null };
  videos: number; poster: string | null; expires_at: string; days_left: number;
};
export type JobList = { jobs: JobRow[]; keep_days: number };

export type Package = { id: string; amount_vnd: number; credits: number };
export type Plan = { id: string; name: string; amount_vnd: number; credits: number; own_ai_key: boolean };
export type PlanList = { plans: Plan[]; plan_days: number; trial: { days: number; credits: number } };
export type Topup = {
  id: string; kind: "topup" | "plan"; code: string; amount_vnd: number; credits: number; status: "pending" | "paid" | "expired" | "review";
  expires_at: string; qr_payload?: string; bank?: { bin: string; account: string; name: string };
};
export type ShopProfile = {
  name: string; industry: string | null; accent_color: string | null; cta: string | null;
  default_voice: string | null; default_template: string | null; has_logo: boolean;
  subtitle_font: string | null; compliance_mode: string | null;
  options: { industries: string[]; templates: { id: string; title: string }[]; cta_max: number; logo_max_mb: number;
    fonts: string[]; compliance_modes: string[] };
};
/** Màn thiết lập (T4.6): bước nào xong suy từ dữ liệu đã lưu. */
export type SetupStepId = "shop" | "product" | "voice" | "ai_key";
export type SetupStatus = { steps: { id: SetupStepId; done: boolean }[]; next: SetupStepId | null; done: boolean };
/** Khóa AI của shop (T4.5): máy chủ chỉ trả 4 ký tự cuối, không bao giờ trả cả khóa. */
export type AiKeyView = {
  key: { provider: string; last4: string; updated_at: string } | null;
  own_ai_key: boolean;
  providers: { id: string; label: string; help: string }[];
};
export type Product = { id: string; name: string; price: string | null; highlights: string | null; images: string[]; updated_at: string | null };
export type ProductList = {
  products: Product[];
  limits: { max_products: number; name_max: number; price_max: number; highlights_max: number; max_images: number; image_max_mb: number };
  /** Ô của công thức tự điền từ sản phẩm (config/xvai/san_pham.yaml): khóa ô → thuộc tính sản phẩm. */
  fill: { text_fields: Record<string, "name" | "price" | "highlights">; image_fields: string[] };
};
export type VoiceOption = { value: string; name: string; gender?: "nu" | "nam" | null; region?: "bac" | "trung" | "nam" | null };
export type OwnVoice = VoiceOption & { id: string; created_at: string };
export type Voices = { builtin: VoiceOption[]; own: OwnVoice[]; consent_text: string; sample_text?: string };

/** T6.8: nghe thử giọng, trả về URL tạm của file MP3 (gọi `URL.revokeObjectURL` khi xong). */
export async function previewVoice(wid: string, voice: string, text: string, speed = 1): Promise<string> {
  let res: Response;
  try {
    res = await fetch(`/api/app/w/${wid}/voices/preview`, {
      method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ voice, text, speed }),
    });
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ, hãy kiểm tra mạng");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(res.status, typeof data?.detail === "string" ? data.detail : "Chưa nghe thử được, hãy thử lại");
  }
  return URL.createObjectURL(await res.blob());
}
export type LedgerRow = { kind: string; delta: number; job_id: string | null; note: string | null; created_at: string };

export type ApiKeyRow = { id: string; name: string; hint: string; created_at: string; last_used_at: string | null; revoked_at: string | null };
export type ApiKeyList = { keys: ApiKeyRow[]; allowed: boolean; reason: string | null; role: string; max_active: number;
  concurrency: { running: number; queued: number }; recent_calls: ApiCall[]; calls_this_month: number };
export type ApiCall = { method: string; path: string; status: number; duration_ms: number; created_at: string };
export type WebhookDelivery = { id: string; event: string; job_id: string | null; url: string; status: "pending" | "succeeded" | "failed";
  attempts: number; response_code: number | null; duration_ms: number | null; created_at: string;
  payload: Record<string, unknown> | null; next_attempt_at: string | null };
export type WebhookInfo = { secret_hint: string | null; rotated_at: string | null; retry_minutes: number[]; role: string;
  deliveries: WebhookDelivery[] };
export type RecipePrice = { id: string; title: string; base: number; per_extra_30s: number; example_3x30s: number };

export const day = (iso: string) => new Date(iso).toLocaleDateString("vi-VN");
export const errorText = (err: unknown) => (err instanceof ApiError ? err.message : "Có lỗi xảy ra, hãy thử lại");
export const vnd = (n: number) => `${n.toLocaleString("vi-VN")} đ`;

/** T6.1: kịch bản chờ duyệt (Figma khung 06). */
export type ScriptText = { hooks: string[]; body: string[]; cta: string; caption: string; hashtags: string[] };
export type ScriptHit = { field: "hooks" | "body" | "cta" | "caption"; index: number | null; text: string; group: string;
  label: string; replacement: string };
export type ScriptView = {
  waiting: boolean; script: ScriptText; max_hooks: number; rewrites_left: number; quick_edits_left?: number;
  compliance: { score: number; hits: ScriptHit[]; per_hook: number[] };
  spoken: { field: string; index: number | null; spoken: string }[];
  limits: { hook: number; caption: number; body_lines: number };
  inputs: Record<string, unknown>;
};

/** T6.6: mẫu đã lưu (Figma khung 04, 05). */
export type FormTemplate = { id: string; name: string; recipe_id: string; recipe_title: string;
  inputs: Record<string, unknown>; created_at: string };

/** T6.7: hàng loạt (Figma khung 10). */
export type BatchResult = { product_id: string; job_id: string | null; error: string | null };
export type BatchEstimate = { credits: number; videos: number; balance: number; enough: boolean };

/** T6.9: thành viên shop (Figma khung 12). */
export type MemberRole = "owner" | "member" | "viewer";
export type Members = {
  members: { user_id: string; email: string; role: MemberRole }[];
  invites: { id: string; email: string; role: MemberRole; expires_at: string }[];
  roles: Record<MemberRole, string>;
};
/** Mã mời giữ tạm trong tab (sessionStorage) khi người được mời cần đăng nhập trước. */
export const INVITE_KEY = "xvai-moi";
