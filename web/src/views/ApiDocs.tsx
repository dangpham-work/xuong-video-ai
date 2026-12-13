"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { CodeBlock, Method } from "@/components/CodeBlock";
import { api, type RecipePrice } from "@/lib/api";

// Hợp đồng API theo docs/xvai/plans/2026-12-12-kế-hoạch-5-api-và-mcp.md, mục 4. Giá đọc từ máy chủ.
// test/xvai/test_llms_txt.py so ENDPOINTS với router /api/open/v1: thêm endpoint thì sửa cả ở đây và llms.txt.
const ENDPOINTS: [string, string, string][] = [
  ["GET", "/balance", "Số dư credit, gói, hạn gói, giới hạn job cùng lúc"],
  ["GET", "/recipes", "Các công thức đang bán, kèm ô nhập và giá"],
  ["GET", "/recipes/{id}", "Ô nhập của một công thức (kiểu, bắt buộc, mặc định) và giá"],
  ["POST", "/jobs/estimate", "Ước tính credit trước khi chạy"],
  ["POST", "/jobs", "Tạo job (multipart: recipe_id, inputs JSON, file), trả 202 kèm job_id"],
  ["GET", "/jobs", "50 job gần nhất, phân trang bằng cursor"],
  ["GET", "/jobs/{id}", "Trạng thái, tiến độ từng trạm, link file khi xong"],
  ["POST", "/jobs/{id}/cancel", "Hủy job lỗi, hoàn 100% credit"],
  ["GET", "/jobs/{id}/files/{name}", "Tải file đầu ra (MP4, báo cáo)"],
  ["GET", "/openapi.json", "Đặc tả OpenAPI 3.1 của phần này"],
];
const ERRORS: [string, string, string][] = [
  ["401", "invalid_api_key", "Thiếu khóa (missing_api_key), khóa sai hoặc đã thu hồi"],
  ["402", "insufficient_credits", "Số dư không đủ, hoặc gói đã hết hạn (plan_expired)"],
  ["403", "plan_not_allowed", "Gói hiện tại chưa có quyền dùng API"],
  ["404", "job_not_found", "Không có job, công thức (recipe_not_found) hoặc file (file_not_found), hoặc thuộc shop khác"],
  ["409", "idempotency_conflict", "Cùng Idempotency-Key nhưng nội dung khác lần trước; hủy job chưa lỗi (job_not_cancellable)"],
  ["422", "invalid_input", "Ô nhập sai, xem chi tiết trong fields"],
  ["429", "concurrency_limit", "Đã có 3 job đang chạy và 5 job đang chờ"],
];
const TOC = [["tong-quan", "Tổng quan"], ["tro-ly-ai", "Dành cho trợ lý AI"], ["xac-thuc", "Xác thực"], ["endpoint", "Endpoint"],
  ["bat-dau", "Bắt đầu nhanh"], ["trang-thai", "Trạng thái job"], ["ma-loi", "Mã lỗi và hoàn credit"], ["webhook", "Webhook"], ["gia", "Giá credit"]];

const PROMPT = `Đọc $XVAI_URL/llms.txt và $XVAI_URL/api/open/v1/openapi.json. Viết hàm tạo video bằng công thức ban_hang_tu_clip: gửi POST /jobs kèm Idempotency-Key (các ô nhập nằm trong ô form inputs dạng chuỗi JSON), rồi hỏi GET /jobs/{id} mỗi 5 giây tới khi succeeded hoặc failed. Khóa API đọc từ biến môi trường XVAI_API_KEY.`;
const MCP = `{
  "mcpServers": {
    "xvai": {
      "type": "http",
      "url": "$XVAI_URL/mcp",
      "headers": { "Authorization": "Bearer xv_live_..." }
    }
  }
}`;
const SAMPLES: Record<string, string> = {
  cURL: `# 1. Tạo job, nhận job_id
curl -X POST $XVAI_URL/api/open/v1/jobs \\
  -H "Authorization: Bearer $XVAI_API_KEY" \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -F recipe_id=ban_hang_tu_clip \\
  -F 'inputs={"product_name":"Áo thun cotton co giãn","highlights":"Vải mát, không xù lông","variants":3,"duration":30}' \\
  -F clips=@clip-1.mp4 \\
  -F webhook_url=https://shop-cua-ban.vn/hooks/xvai

# 2. Hỏi trạng thái
curl $XVAI_URL/api/open/v1/jobs/$JOB_ID \\
  -H "Authorization: Bearer $XVAI_API_KEY"`,
  Python: `import json, os, time, uuid, requests

BASE = os.environ["XVAI_URL"] + "/api/open/v1"
H = {"Authorization": "Bearer " + os.environ["XVAI_API_KEY"]}

with open("clip-1.mp4", "rb") as clip:
    r = requests.post(f"{BASE}/jobs", headers={**H, "Idempotency-Key": str(uuid.uuid4())},
                      data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(
                          {"product_name": "Áo thun cotton", "highlights": "Vải mát", "variants": 3, "duration": 30})},
                      files={"clips": clip})
job_id = r.json()["job_id"]

while (job := requests.get(f"{BASE}/jobs/{job_id}", headers=H).json())["status"] not in ("succeeded", "failed"):
    time.sleep(5)
print(job["status"], job.get("files"))`,
  "Node.js": `import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";

const BASE = process.env.XVAI_URL + "/api/open/v1";
const H = { Authorization: "Bearer " + process.env.XVAI_API_KEY };

const form = new FormData();
form.set("recipe_id", "ban_hang_tu_clip");
form.set("inputs", JSON.stringify({ product_name: "Áo thun cotton", highlights: "Vải mát", variants: 3, duration: 30 }));
form.set("clips", new Blob([await readFile("clip-1.mp4")]), "clip-1.mp4");
const { job_id } = await (await fetch(BASE + "/jobs", {
  method: "POST", headers: { ...H, "Idempotency-Key": randomUUID() }, body: form,
})).json();

let job;
do {
  await new Promise((r) => setTimeout(r, 5000));
  job = await (await fetch(BASE + "/jobs/" + job_id, { headers: H })).json();
} while (!["succeeded", "failed"].includes(job.status));`,
};
const HOOK = `POST /hooks/xvai
X-Xvai-Signature: t=1765512000,v1=5d41402abc4b...
Content-Type: application/json

{
  "event": "job.succeeded",
  "job_id": "9f2c1e7a-...",
  "status": "succeeded",
  "files": [{ "name": "v1.mp4", "url": "https://.../files/v1.mp4" }],
  "created_at": "2026-12-12T08:00:00Z"
}`;

function Section({ id, title, lead, children }: { id: string; title: string; lead?: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="flex scroll-mt-6 flex-col gap-4">
      <h2 id={`${id}-h`} className="text-2xl font-bold">{title}</h2>
      {lead && <p className="text-ink-soft">{lead}</p>}
      {children}
    </section>
  );
}

const card = "rounded-xl border border-line bg-white";

/** Trang Tài liệu API công khai (Figma 15). */
export function ApiDocs() {
  const [prices, setPrices] = useState<RecipePrice[] | null>(null);
  const [priceFailed, setPriceFailed] = useState(false);
  const [lang, setLang] = useState("cURL");
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    let live = true;
    api<{ recipes: RecipePrice[] }>("/recipe-prices").then((r) => live && setPrices(r.recipes)).catch(() => live && setPriceFailed(true));
    return () => { live = false; };
  }, []);

  return (
    <>
      <header className="bg-ink text-paper">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4">
          <Link href="/"><span className="inline-block -rotate-2 bg-tape px-2 py-0.5 font-bold text-ink">Xưởng Video AI</span></Link>
          <nav aria-label="Chính" className="flex items-center gap-5 text-sm font-medium">
            <Link href="/#gia" className="hidden underline-offset-4 hover:underline sm:inline">Bảng giá</Link>
            <span aria-current="page" className="font-bold">Tài liệu API</span>
            <Link href="/dang-nhap" className="underline-offset-4 hover:underline">Đăng nhập</Link>
          </nav>
        </div>
      </header>

      <div className="mx-auto flex max-w-6xl gap-12 px-5 py-10">
        <nav aria-label="Mục lục" className="sticky top-6 hidden h-fit w-52 shrink-0 flex-col gap-1 lg:flex">
          <p className="mb-2 text-xs font-bold uppercase tracking-wider text-ink-mute">Tài liệu API · v1</p>
          {TOC.map(([id, label]) => <a key={id} href={`#${id}`} className="rounded-md px-3 py-1.5 text-sm font-medium text-ink-soft hover:bg-tape-wash hover:text-ink">{label}</a>)}
        </nav>

        <main className="flex min-w-0 flex-1 flex-col gap-14">
          <section id="tong-quan" className="flex flex-col items-start gap-5">
            <span className="rounded bg-tape-wash px-2 py-1 text-xs font-bold text-tape-deep">API và MCP · v1</span>
            <h1 className="text-3xl font-bold leading-tight md:text-4xl">Đưa Xưởng Video AI vào hệ thống của bạn bằng một khóa API</h1>
            <p className="max-w-2xl text-lg text-ink-soft">Gọi bằng REST với một khóa API. Tạo video theo công thức, theo dõi từng trạm, tải MP4. Credit trừ chung ví với web, giá như trên web. Dành cho gói Bán chạy.</p>
            <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row">
              <Link href="/dang-nhap" className="flex h-12 items-center justify-center rounded-md bg-tape px-6 font-bold">Lấy khóa API</Link>
              <button type="button" onClick={() => navigator.clipboard.writeText(PROMPT).then(() => setCopied(true))}
                className="h-12 rounded-md border-[1.5px] border-ink px-6 font-bold">{copied ? "Đã chép prompt" : "Chép prompt cho trợ lý AI"}</button>
            </div>
          </section>

          <section id="tro-ly-ai" aria-labelledby="tro-ly-ai-h" className="flex scroll-mt-6 flex-col gap-4 rounded-xl bg-ink p-5 text-paper md:p-8">
            <h2 id="tro-ly-ai-h" className="text-xl font-bold">Để trợ lý AI tự đấu nối</h2>
            <p className="text-ink-mute">Dán prompt vào Claude Code, Cursor hoặc ChatGPT: trợ lý đọc <a href="/llms.txt" className="font-medium text-paper underline underline-offset-4">llms.txt</a> và <a href="/api/open/v1/openapi.json" className="font-medium text-paper underline underline-offset-4">openapi.json</a> rồi tự viết code gọi API.</p>
            <div className="grid gap-4 md:grid-cols-2">
              <CodeBlock title="Prompt cho trợ lý AI" code={PROMPT} wrap />
              <div className="flex flex-col gap-2">
                <CodeBlock title="Cấu hình MCP (JSON)" code={MCP} wrap />
                <p className="text-sm text-ink-mute">Thêm cấu hình này vào Claude Code, Cursor hoặc trợ lý có MCP: trợ lý gọi thẳng 4 công cụ dưới đây mà không cần viết code. Qua MCP chỉ gửi được link video (ô <code className="font-mono">video_links</code>), không gửi file.</p>
              </div>
            </div>
            <p className="flex flex-wrap items-center gap-2 text-sm text-ink-mute">
              4 công cụ:{["get_balance", "list_recipes", "create_video_job", "get_job"].map((t) =>
                <code key={t} className="rounded bg-ink-2 px-2 py-0.5 font-mono text-xs text-tape-wash">{t}</code>)}
            </p>
          </section>

          <Section id="xac-thuc" title="Xác thực" lead="Gửi khóa trong đầu đề của mọi request. Khóa có dạng xv_live_ và 32 ký tự, chỉ hiện đủ một lần lúc tạo.">
            <CodeBlock title="Đầu đề" code={"Authorization: Bearer xv_live_9fK2...\n# hoặc\nX-API-Key: xv_live_9fK2...\n\n# Khi tạo job (POST /jobs), thêm khóa chống trùng:\nIdempotency-Key: 7c1e4a2b-0d3f-4c8e-9b61-2f5a8d0e3c47"} />
            <ul className={`${card} flex flex-col gap-2 p-5 text-sm`}>
              <li>• Chỉ đặt khóa ở máy chủ của bạn. Không đưa vào app, trình duyệt hay kho code.</li>
              <li>• Gửi lại cùng Idempotency-Key trong 24 giờ thì nhận lại đúng kết quả cũ, không bị trừ credit lần hai.</li>
              <li>• Thu hồi khóa ở trang Khóa API. Khóa đã thu hồi bị từ chối ngay (401).</li>
            </ul>
          </Section>

          <Section id="endpoint" title="Endpoint" lead="Mọi đường dẫn bắt đầu bằng $XVAI_URL/api/open/v1. Dữ liệu trả về dạng JSON, trừ file video.">
            <ul aria-label="Endpoint" className={`${card} divide-y divide-line`}>
              {ENDPOINTS.map(([m, p, d]) => (
                <li key={m + p} className="flex flex-col gap-1 px-5 py-3 md:flex-row md:items-center md:gap-4">
                  <span className="flex items-center gap-3 md:w-80"><Method m={m} /><code className="font-mono text-sm">{p}</code></span>
                  <span className="text-sm text-ink-soft">{d}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section id="bat-dau" title="Bắt đầu nhanh" lead="Tạo một job bán hàng từ clip, rồi hỏi trạng thái mỗi 5 giây. Hoặc đặt webhook_url để được báo khi xong.">
            <div role="tablist" aria-label="Ngôn ngữ" className="flex gap-6 border-b border-line">
              {Object.keys(SAMPLES).map((l) => (
                <button key={l} role="tab" aria-selected={lang === l} onClick={() => setLang(l)}
                  className={`-mb-px border-b-2 py-2 ${lang === l ? "border-tape font-bold" : "border-transparent font-medium text-ink-soft"}`}>{l}</button>
              ))}
            </div>
            <CodeBlock title={lang} code={SAMPLES[lang]} />
          </Section>

          <Section id="trang-thai" title="Trạng thái job" lead="Job chạy bất đồng bộ qua các trạm: tải nguồn, cắt lặng, viết kịch bản, đọc giọng, dựng.">
            <p className={`${card} flex flex-wrap items-center gap-3 p-5 font-mono text-sm`}>
              <span>queued</span>→<span>running</span>→<span className="font-bold text-done">succeeded</span>hoặc<span className="font-bold text-fail">failed</span>
            </p>
          </Section>

          <Section id="ma-loi" title="Mã lỗi và hoàn credit" lead={'Thân lỗi luôn có dạng {"error": {"code", "message"}}, message viết bằng tiếng Việt để hiện thẳng cho người dùng. Không lỗi nào trừ credit.'}>
            <ul aria-label="Mã lỗi" className={`${card} divide-y divide-line`}>
              {ERRORS.map(([h, c, d]) => (
                <li key={h} className="flex flex-col gap-1 px-5 py-3 md:flex-row md:items-center md:gap-4">
                  <span className="flex items-center gap-3 md:w-72"><code className="font-mono text-sm font-bold text-tape-deep">{h}</code><code className="font-mono text-sm">{c}</code></span>
                  <span className="text-sm text-ink-soft">{d}</span>
                </li>
              ))}
            </ul>
            <div className="rounded-xl bg-tape-wash p-5">
              <p className="font-bold">Job lỗi không làm mất credit</p>
              <p className="text-sm">Credit của job lỗi được giữ lại để bạn chạy tiếp từ trạm hỏng mà không bị trừ lần hai. Không muốn chạy tiếp thì gọi POST /jobs/{"{id}"}/cancel để được hoàn 100%. Job lỗi để quá hạn cũng tự được hoàn.</p>
            </div>
          </Section>

          <Section id="webhook" title="Webhook" lead="Đặt webhook_url (chỉ https) khi tạo job. Xưởng gửi POST tới địa chỉ đó khi job xong hoặc lỗi. Máy chủ của bạn không trả 2xx thì Xưởng gửi lại sau 1, 5 và 30 phút.">
            <div className="grid gap-4 md:grid-cols-2">
              <CodeBlock title="Request Xưởng gửi tới" code={HOOK} />
              <ol className={`${card} flex list-decimal flex-col gap-3 p-5 pl-10 text-sm`}>
                <li>Tách t và v1 trong đầu đề X-Xvai-Signature.</li>
                <li>Từ chối nếu t lệch quá 5 phút so với giờ máy bạn, để chặn request cũ bị gửi lại.</li>
                <li>Tính HMAC-SHA256 của chuỗi &quot;{"{t}"}.{"{thân request gốc}"}&quot; bằng khóa bí mật webhook (xem ở trang Webhook).</li>
                <li>So với v1 bằng hàm so sánh an toàn thời gian (compare_digest). Khớp mới xử lý.</li>
              </ol>
            </div>
          </Section>

          <Section id="gia" title="Giá credit" lead="Giá như trên web, 1 credit = 1.000đ. Job xong chỉ thu phần đã giao: video nào không dựng được thì hoàn phần đó.">
            {priceFailed && <p className="text-ink-soft">Chưa tải được bảng giá, hãy tải lại trang.</p>}
            {prices && (
              <ul aria-label="Giá credit" className={`${card} divide-y divide-line`}>
                <li className="hidden gap-4 px-5 py-2 text-xs font-bold uppercase text-ink-mute md:flex">
                  <span className="flex-1">Công thức</span><span className="w-28">30 giây đầu</span><span className="w-32">Mỗi 30 giây thêm</span><span className="w-36">3 phiên bản 30 giây</span>
                </li>
                {prices.map((p) => (
                  <li key={p.id} className="flex flex-col gap-1 px-5 py-3 text-sm md:flex-row md:items-center md:gap-4">
                    <span className="flex flex-1 flex-col"><span className="font-medium">{p.title}</span><code className="font-mono text-xs text-ink-soft">{p.id}</code></span>
                    <span className="md:w-28"><span className="text-ink-soft md:hidden">30 giây đầu: </span>{p.base} credit</span>
                    <span className="md:w-32"><span className="text-ink-soft md:hidden">Mỗi 30 giây thêm: </span>{p.per_extra_30s} credit</span>
                    <span className="font-bold md:w-36"><span className="font-normal text-ink-soft md:hidden">3 phiên bản 30 giây: </span>{p.example_3x30s} credit</span>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <section className="flex flex-col items-start gap-4 rounded-xl bg-ink p-6 text-paper md:flex-row md:items-center md:p-8">
            <div className="flex-1">
              <h2 className="text-xl font-bold">Sẵn sàng đấu nối?</h2>
              <p className="text-ink-mute">Có gói Bán chạy là tạo được khóa ngay. Mỗi shop tối đa 5 khóa đang dùng.</p>
            </div>
            <Link href="/dang-nhap" className="flex h-12 items-center rounded-md bg-tape px-6 font-bold text-ink">Lấy khóa API</Link>
          </section>
        </main>
      </div>
    </>
  );
}
