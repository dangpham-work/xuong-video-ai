# Kế hoạch 5: API và MCP cho đối tác

Ngày 12/12/2026. **Trạng thái:** Đăng đồng ý 7 đề xuất về phạm vi (mục 2) và giao làm T5.0. T5.0–T5.6 đã có code, chưa merge (12/12/2026). PR xếp chồng: #49 → #50 (T5.1) → #52 (T5.2) → #53 (T5.3) → #54 (T5.4) → #55 (T5.5) → #51 (T5.6). Còn T5.7 (MCP, đợt 2), T5.8.

**Khác kế hoạch (đã làm):**
- Migration tách theo thẻ: 0005 khóa API + bảng `webhook_deliveries`, 0006 nhật ký gọi API, 0007 Idempotency-Key, 0008 `jobs.webhook_url` + thân đã gửi.
- Khóa bí mật webhook suy ra bằng HMAC từ `XVAI_WEBHOOK_SECRET` (không lưu, không cần Fernet); đổi khóa là tăng phiên bản.
- Thêm nhật ký gọi API (Đăng chọn giữ 30 ngày) và thẻ "Gọi gần đây"; thêm `GET /api/app/recipe-prices` công khai.
- `GET /recipes/{id}` trả định nghĩa ô nhập của công thức, chưa đổi sang JSON Schema.
- Prompt cho trợ lý AI nằm trong trang Tài liệu, không ở `api_doi_tac.yaml`.
- Webhook gửi bằng dịch vụ compose mới `webhooks` (vòng 10 giây), không nằm trong worker.
- Menu web đổi sang thanh ngang (Đăng yêu cầu), mục "API & MCP".

**Việc phát sinh:**
- Giới hạn 3 job chạy + 5 job chờ mới chặn lúc nhận job (tối đa 8 job chờ hoặc chạy); worker chưa giới hạn 3 job chạy cùng lúc cho từng shop.
- Mỗi job chỉ gửi một `job.failed`: job lỗi, chạy tiếp rồi lại lỗi thì không gửi lần hai.
- Figma: menu vẽ "Thư viện", "Giọng đọc" riêng; web giữ "Công cụ ▾ · Ví credit" (Đăng chọn giữ như web).

## 1. Mục tiêu

Khách có gói Bán chạy tạo một API key trên web, rồi dùng key đó để gọi Xưởng từ code của mình hoặc từ trợ lý AI (Claude Code, Cursor, ChatGPT) qua MCP. Qua API, khách tạo video theo công thức, hỏi tiến độ, tải video và xem số dư. Credit tính như trên web và trừ chung một ví.

Mẫu tham khảo là trang tài liệu API của một dịch vụ video AI khác, mà Đăng gửi ngày 12/12/2026. Kế hoạch **chỉ lấy các chức năng** của trang đó (API key, job bất đồng bộ, `Idempotency-Key`, webhook có chữ ký, bảng mã lỗi, OpenAPI, `llms.txt`, MCP, code mẫu). Giao diện theo phong cách riêng của Xưởng, không chép logo, màu hay câu chữ của trang đó.

**Xong khi (đợt 1, REST):**
1. Chủ workspace có gói Bán chạy tạo được key trên web. Key chỉ hiện đủ **một lần**; sau đó web chỉ hiện tiền tố và 4 ký tự cuối.
2. Dùng `curl` với key đó thì tạo được job, hỏi được trạng thái và tải được MP4.
3. Gửi lại cùng một `Idempotency-Key` thì chỉ có một job và chỉ bị trừ credit một lần.
4. Đặt `webhook_url` thì khi job xong hoặc lỗi sẽ có request tới, kèm chữ ký HMAC kiểm được bằng secret của workspace.
5. Key đã thu hồi, key sai, hay gói hết hạn đều bị trả đúng mã lỗi ở mục 4.
6. Key của workspace A không đọc được job của workspace B (trả 404).
7. `test/xvai` xanh, ruff sạch, `tsc` và Playwright của phần web mới xanh.

**Xong khi (đợt 2, MCP):** thêm server `/mcp` vào cấu hình Claude Code, gõ "tạo video bán hàng từ clip này" thì Claude gọi được tool tạo job, rồi hỏi trạng thái tới khi có link video.

**Ngoài phạm vi:** bán lại model (chat, tạo ảnh, tạo video tự do); công cụ xóa logo hay watermark (AGENTS.md cấm); playground gọi thử ngay trên trang; code mẫu PHP; OAuth; giới hạn số request mỗi phút (chỉ giới hạn số job chạy cùng lúc); SDK đóng gói lên PyPI hay npm.

## 2. Quyết định đã chốt (Đăng đồng ý 12/12/2026)

| # | Câu hỏi | Chốt |
| :--- | :--- | :--- |
| 1 | Thiết kế trước hay code luôn | Vẽ 3 màn trên Figma trước (tài liệu API, quản lý key, webhook), rồi mới code. Gói Figma ít lượt gọi MCP, nên gộp cả 3 màn vào một hai lệnh `use_figma` |
| 2 | Ai được dùng API | Chỉ gói Bán chạy (cả Trọn gói và Tự có khóa); dùng thử và gói Khởi đầu không có. Theo Kế hoạch 4 chưa có gói agency, nên đề xuất ban đầu "gói cao nhất và agency" được hiểu là gói Bán chạy |
| 3 | Giá credit qua API | Bằng giá trên web, dùng chung ví |
| 4 | Số job cùng lúc | 3 job đang chạy và 5 job chờ cho mỗi workspace |
| 5 | MCP | Làm ở đợt 2, sau khi REST chạy ổn |
| 6 | Code mẫu | cURL, Python, Node.js |
| 7 | Thứ tự | Bắt đầu code sau khi đã merge #45, #46, #47 |

Mọi con số (gói được dùng API, giới hạn job, thời hạn lưu khóa idempotency, số lần gửi lại webhook) đặt trong `config/xvai/api_doi_tac.yaml`, không viết cứng trong code.

## 3. Đã có và còn thiếu

| Phần | Hiện trạng (đọc code ngày 12/12/2026) | Việc cần làm |
| :--- | :--- | :--- |
| Tạo job theo công thức, giữ credit | Có: `saas/routes_jobs.py` `create_job` (form multipart, `credit.hold`) | Tách phần lõi ra một hàm dùng chung cho web và API |
| Trạng thái job | Có: `queued`, `running`, `done`, `failed` trong bảng `jobs`; `jobs_sync.py` đồng bộ từ `job.json` | Đặt tên trạng thái công khai và giữ ổn định |
| Hoàn credit | Job lỗi được **giữ** credit để chạy tiếp; hoàn 100% khi hủy (`/cancel`) hoặc khi dọn job lỗi quá hạn | Ghi đúng như vậy vào tài liệu, có endpoint hủy. Không đổi luật credit |
| Số dư | Có: `/w/{wid}/wallet` | Bọc thành `GET /balance` |
| Xác thực | Chỉ có cookie phiên (`deps.current_user`) | API key (T5.1) |
| Idempotency, webhook đi, giới hạn job cùng lúc | Không có | T5.3, T5.4 |
| `/api/v1/xvai` | API nội bộ của GĐ1, dùng token chung, không gắn workspace | Giữ nguyên, không mở ra ngoài. API đối tác dùng prefix riêng |

## 4. Hợp đồng API (bản nháp, chốt ở T5.2)

Prefix: `/api/open/v1`. Hiện `web/next.config.ts` chỉ chuyển `/api/app/*` sang FastAPI, nên T5.2 thêm một dòng rewrite cho `/api/open/*` (T5.7 thêm `/mcp`). Đổi tên prefix thì chỉ sửa ở router và rewrite.

**Xác thực:** `Authorization: Bearer xv_live_<32 ký tự>` hoặc `X-API-Key: xv_live_...`. Database chỉ lưu SHA-256 của key cùng tiền tố 8 ký tự để tra cứu. Mỗi key gắn với một workspace và người tạo. Một workspace có tối đa 5 key còn hiệu lực.

| Method | Đường dẫn | Việc | Trả về |
| :--- | :--- | :--- | :--- |
| GET | `/balance` | Số dư, gói, hạn gói, giới hạn job cùng lúc | 200 |
| GET | `/recipes` | Công thức đang bán, kèm ô nhập và giá | 200 |
| GET | `/recipes/{id}` | Ô nhập của một công thức (JSON Schema rút từ YAML) | 200 |
| POST | `/jobs/estimate` | Ước tính credit | 200 |
| POST | `/jobs` | Tạo job (multipart: `recipe_id`, các ô, file hoặc URL; tùy chọn `webhook_url`) | 202 `{job_id, status}` |
| GET | `/jobs` | 50 job gần nhất, có `cursor` | 200 |
| GET | `/jobs/{id}` | Trạng thái, tiến độ từng trạm, link file khi xong | 200 |
| POST | `/jobs/{id}/cancel` | Hủy job lỗi, hoàn 100% credit | 200 |
| GET | `/jobs/{id}/files/{name}` | Tải file đầu ra | 200 (file) |
| GET | `/openapi.json` | OpenAPI 3.1, chỉ phần `/api/open/v1` | 200 |

Trạng thái công khai: `queued` → `running` → `succeeded` hoặc `failed`. Ánh xạ từ `done` trong bảng sang `succeeded` nằm ở một hàm duy nhất, để sau này đổi trạng thái nội bộ thì API vẫn giữ nguyên.

**Mã lỗi**, thân lỗi luôn có dạng `{"error": {"code": "...", "message": "<tiếng Việt>"}}`:

| HTTP | `code` | Khi nào | Có trừ credit không |
| :--- | :--- | :--- | :--- |
| 401 | `missing_api_key`, `invalid_api_key` | Thiếu key, key sai hoặc đã thu hồi | Không |
| 402 | `insufficient_credits`, `plan_expired` | Thiếu credit, gói hết hạn | Không |
| 403 | `plan_not_allowed` | Gói không có quyền dùng API | Không |
| 404 | `job_not_found`, `recipe_not_found` | Không có, hoặc thuộc workspace khác | Không |
| 409 | `idempotency_conflict` | Cùng `Idempotency-Key` nhưng nội dung khác | Không |
| 422 | `invalid_input` | Ô nhập sai, kèm `fields` | Không |
| 429 | `concurrency_limit` | Vượt 3 job chạy và 5 job chờ | Không |

**Webhook:** khi job sang `succeeded` hoặc `failed`, gửi `POST webhook_url` với thân `{event, job_id, status, files, created_at}` và đầu đề `X-Xvai-Signature: t=<unix>,v1=<hex HMAC-SHA256(secret, "{t}.{raw_body}")>`. Bên nhận nên từ chối request có `t` lệch quá 5 phút, để chặn kẻ gửi lại request cũ. Nếu bên nhận không trả 2xx thì gửi lại sau 1, 5, 30 phút, tối đa 3 lần, rồi ghi `failed`. Mỗi workspace có một secret, xem và đổi trên trang Webhook.

**Chặn SSRF:** `webhook_url` và URL nguồn video chỉ nhận `https`, và chặn địa chỉ IP nội bộ, loopback, link-local, kể cả khi tên miền phân giải ra các địa chỉ này. Kiểm lại IP lúc gửi, không chỉ lúc nhận.

## 5. Các thẻ

Mỗi thẻ một nhánh `feat/t5-<số>-<tên>`, một PR. Viết test thấy đỏ trước.

### T5.0 Thiết kế 3 màn trên Figma
- **File:** Figma `c20xQO8gdUvFPg3q0npRbA`, trang "Máy tính" thêm 3 khung 1440 px: 15 Tài liệu API, 16 Khóa API, 17 Webhook. Trang "Điện thoại" thêm bản 390 px của màn 16.
- Dùng token và component đã có trên trang "Component".
- Màn 15 gồm: phần mở đầu và nút lấy key; khối "Dành cho trợ lý AI" (prompt chép một chạm, cấu hình MCP JSON); bảng xác thực; bảng endpoint; tab code mẫu cURL, Python, Node; bảng mã lỗi; luật hoàn credit; webhook và cách kiểm chữ ký; giá theo công thức (đọc từ bảng giá).
- Màn 16 gồm: danh sách key (tên, tiền tố, 4 ký tự cuối, lần dùng gần nhất, nút thu hồi); hộp thoại tạo key chỉ hiện key **một lần**, có nút chép và lời nhắc cất giữ.
- Màn 17 gồm: secret (ẩn, bấm mới hiện, nút đổi secret), 50 lần gửi gần nhất (trạng thái, mã HTTP, nút gửi lại).
- **Kiểm:** chụp ảnh từng khung bằng `node.screenshot()` để Đăng xem; Đăng duyệt rồi mới làm T5.6.
- **Kết quả (12/12/2026):** trang "Máy tính" có thêm khung 15 Tài liệu API (1440×4865), 16 Khóa API, 16b Khóa vừa tạo (hộp thoại hiện khóa một lần), 17 Webhook; trang "Điện thoại" có thêm bản 390 px của cả 4 màn: 15 Tài liệu API, 16 Khóa API, 16b Khóa vừa tạo (dạng tấm trượt từ dưới lên), 17 Webhook. Thêm 2 component dùng chung trong section "Component API (T5.0)": `Khối code` (thuộc tính Tiêu đề, Mã) và `Phương thức HTTP`. Màu, khoảng cách, bo góc gắn biến của bộ "Xưởng"; chữ dùng text style có sẵn, mã dùng JetBrains Mono. Đã kiểm bằng ảnh chụp: không có chữ bị cắt hay đè nhau.
- **Còn để T5.6 quyết:** mục API nằm dưới "Cài đặt shop" (tab Khóa API, Webhook), vì component Thanh bên chưa có mục riêng cho nhà phát triển. Số liệu và nhật ký gọi trong khung là dữ liệu mẫu; thẻ "Gọi gần đây" và "Job qua API tháng này" cần thêm API ghi nhật ký gọi, chưa có trong T5.1–T5.4.

### T5.1 API key
- **File:** migration `0005_api_keys.py` (nối sau `0004` của Kế hoạch 4), `saas/models.py` (bảng `api_keys`), `saas/api_keys.py` (mới), `saas/deps.py` (thêm `api_key_scope`), `saas/routes_api_keys.py` (mới, các route web có cookie: tạo, liệt kê, thu hồi), `config/xvai/api_doi_tac.yaml` (mới).
- Sinh key bằng `secrets.token_urlsafe`; so khớp bằng `hmac.compare_digest`; cập nhật `last_used_at` tối đa một lần mỗi phút.
- Chỉ chủ workspace (owner) được tạo và thu hồi key.
- **Kiểm:** `test/xvai/saas/test_api_keys.py`: key không nằm nguyên văn trong database; key đã thu hồi trả 401; gói Khởi đầu trả 403; key của A không vào được workspace B; key không xuất hiện trong log (tìm chuỗi key trong log khi chạy test).

### T5.2 Các endpoint `/api/open/v1`
- **File:** `saas/routes_open_api.py` (mới), `saas/job_service.py` (mới, tách lõi `create_job` ra từ `routes_jobs.py`, route web gọi lại hàm này), `saas/routes_jobs.py` (sửa ít nhất có thể), `app/asgi.py` (`include_router`), `web/next.config.ts` (rewrite `/api/open/*`).
- `GET /openapi.json` sinh từ chính router này, chỉ có phần `/api/open/v1`.
- **Kiểm:** `test_open_api.py` cho từng dòng của bảng endpoint và bảng mã lỗi; test hồi quy để route web vẫn chạy như cũ (`test_credit_api.py`, `test_isolation.py` xanh, không sửa test).

### T5.3 Idempotency và giới hạn job cùng lúc
- **File:** migration `0005` (chung với T5.1), bảng `idempotency_keys` (workspace, khóa, băm nội dung request, mã và thân response, hạn 24 giờ); `saas/idempotency.py` (mới); `saas/job_service.py`; `saas/cleanup.py` (xóa khóa quá hạn).
- Giới hạn job đếm trong cùng giao dịch tạo job, khóa dòng workspace (`SELECT ... FOR UPDATE`) để hai request cùng lúc không vượt giới hạn.
- **Kiểm:** gửi cùng khóa hai lần thì chỉ có một job và một lần trừ credit; cùng khóa nhưng khác nội dung trả 409; 10 request song song thì không quá 3 + 5 job; bị 429 thì không trừ credit.

### T5.4 Webhook gửi đi
- **File:** migration `0006_webhooks.py` (bảng `webhook_deliveries`, cột `webhook_secret` của workspace được mã hóa bằng Fernet như khóa AI ở T4.5), `saas/webhooks.py` (mới: ký, chặn SSRF, gửi lại), `saas/jobs_sync.py` (khi job đổi trạng thái thì xếp một lần gửi), `saas/routes_api_keys.py` (xem, đổi secret, liệt kê và gửi lại).
- Việc gửi chạy ở worker, không chặn request API; timeout 10 giây; không đi theo redirect.
- **Kiểm:** máy chủ HTTP giả nhận đúng thân và chữ ký đúng; chữ ký sai khi đổi một byte; URL `http://127.0.0.1`, `http://169.254.169.254` và tên miền phân giải ra IP nội bộ đều bị từ chối; bên nhận trả 500 thì gửi lại đúng số lần.

### T5.5 `llms.txt` và prompt cho trợ lý AI
- **File:** `web/public/llms.txt` (mới), `config/xvai/api_doi_tac.yaml` (mục `ai_prompt`).
- `llms.txt` tóm tắt API cho model đọc: xác thực, luồng tạo rồi hỏi trạng thái, mã lỗi, link `openapi.json`.
- **Kiểm:** test so danh sách endpoint trong `llms.txt` với router, để tài liệu không lệch khỏi code.

### T5.6 Giao diện web: trang Tài liệu API, Khóa API, Webhook
- **Trước khi làm:** đọc skill `frontend-design`; đã có ảnh duyệt của T5.0.
- **File:** `web/src/app/api-docs/page.tsx` (trang công khai), `web/src/views/ApiKeys.tsx` (mới), `web/src/views/Webhooks.tsx` (mới), `web/src/components/CodeTabs.tsx` (mới), `web/src/components/Shell.tsx` (thêm mục menu), `web/e2e/api-keys.spec.ts` (mới).
- Giá trong trang tài liệu đọc từ `/api/open/v1/recipes`, không gõ tay.
- **Kiểm:** Playwright: tạo key, thấy key một lần, tải lại trang chỉ còn 4 ký tự cuối, thu hồi rồi gọi `curl` bằng key đó bị 401; `tsc`, eslint.

### T5.7 MCP server (đợt 2)
- **File:** `app/xvai/mcp_server.py` (mới), `app/asgi.py`, `web/next.config.ts` (rewrite `/mcp`), `pyproject.toml` (thêm gói `mcp`, SDK Python chính thức; giấy phép ghi là MIT, kiểm lại và thêm dòng vào bảng giấy phép của `bối-cảnh.md` trước khi cài).
- Transport Streamable HTTP ở `/mcp`, xác thực bằng chính API key.
- 4 tool: `get_balance`, `list_recipes`, `create_video_job` (nhận URL nguồn, không nhận file), `get_job`. Mô tả tool viết bằng tiếng Việt và tiếng Anh, đặt trong `config/xvai/api_doi_tac.yaml`.
- **Kiểm:** test gọi `tools/list` và `tools/call` qua client MCP thật trong test; Đăng thử thật bằng Claude Code (`claude mcp add --transport http xvai <url> --header "Authorization: Bearer ..."`).

### T5.8 Nghiệm thu và tài liệu
- Chạy lại 7 tiêu chí đợt 1 trên Docker (`compose.yaml`), dán kết quả `curl` vào PR.
- Cập nhật `lộ-trình.md`, `hướng-dẫn-triển-khai.md` (biến môi trường mới) và bảng giấy phép.

## 6. Thứ tự và phụ thuộc

```
#45, #46, #47 merge  →  T5.0 (Figma, Đăng duyệt)
                     →  T5.1 → T5.2 → T5.3 → T5.4 → T5.5
                                         T5.0 + T5.2 → T5.6
                     →  (đợt 2) T5.7  →  T5.8
```

T5.1–T5.5 không chờ T5.0, vì không có giao diện. Mỗi lần chỉ làm một thẻ, vì máy có 14 GB RAM.

| Thẻ | Mức khó | Ai làm | Ai kiểm |
| :--- | :--- | :--- | :--- |
| T5.0 | 2 | Claude (Opus) | Đăng xem ảnh |
| T5.1, T5.3, T5.4, T5.7 | 3 (khóa, migration, bảo mật) | Claude (Opus) | Opus tự soát + Đăng đọc phần chữ ký và băm key |
| T5.2 | 2 | Claude (Opus) tách `job_service`, agent `lam-theo-mau` làm route | `soat-code` |
| T5.5, T5.6 | 1–2 | `lam-theo-mau` | `soat-code` |
| T5.8 | 1 | `viec-vat` | Đăng |

## 7. Rủi ro đã biết

- Tách `create_job` ra `job_service` đụng luồng web đang chạy. Giảm rủi ro bằng cách để bộ test hiện có bảo vệ, không sửa test.
- Rewrite của Next.js tính lúc build, và Caddy ở `compose.production.yaml` đẩy mọi request vào web. T5.2 phải gọi thử qua Docker, không chỉ chạy `uvicorn` trên máy. Streamable HTTP của MCP cần proxy không gom bộ đệm response, nên T5.7 phải kiểm qua Caddy.
- Job lỗi bị **giữ** credit tới khi khách hủy hoặc job quá hạn. Khách dùng API có thể tưởng đã bị trừ tiền, nên tài liệu và webhook `failed` phải ghi rõ "gọi `/cancel` để hoàn credit".
- Gói Figma ít lượt gọi MCP: nếu hết lượt giữa T5.0 thì làm T5.6 theo mô tả ở T5.0, rồi vẽ Figma sau.

## 8. Phần Đăng nên tự làm (để còn tự giải thích được khi bảo vệ)

- Tự viết hàm kiểm chữ ký webhook ở phía bên nhận (khoảng 10 dòng Python), rồi chạy với request do T5.4 gửi tới.
- Tự viết mô tả cho 4 tool MCP ở T5.7, thử với Claude Code và ghi lại lần nào model gọi sai tool.
