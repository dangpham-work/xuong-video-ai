# Kế hoạch Giai đoạn 2: web app và MVP thương mại

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Ngày viết: 08/12/2026. Trạng thái: **Đăng duyệt 08/12/2026**, đồng ý cả 10 đề xuất ở mục 6, bỏ qua bước Gemini phản biện. Phạm vi phiên đầu: T2.1–T2.12, mỗi thẻ một PR; dừng trước chuyển khoản thật, deploy, mở thử.
Người viết: Claude Opus 5.5. [phân-công.md](../phân-công.md) mục 9 ghi phần M12 (thanh toán, cô lập dữ liệu) nên viết bằng Fable 5.2; Đăng muốn soát thêm thì mở phiên Fable, đọc mục 3, 5 và các thẻ T2.2–T2.5.

**Goal:** Shop tự đăng ký, nạp tiền bằng VietQR, chọn công thức, tạo và tải video bán hàng trên web app; credit tính đúng (trừ khi job xong, hoàn 100% khi lỗi hệ thống, không trừ hai lần khi chạy tiếp) và dữ liệu giữa các shop cô lập tuyệt đối.

**Architecture:** FastAPI vẫn là nơi duy nhất giữ luật nghiệp vụ: thêm Postgres (người dùng, workspace, job, sổ credit, giao dịch nạp) qua SQLAlchemy 2 và Alembic, đăng nhập bằng phiên lưu trong Postgres (cookie `httpOnly`), mọi truy vấn đi qua một lớp `WorkspaceScope` bắt buộc có `workspace_id`. Đường ống trạm của GĐ1 giữ nguyên; job của web app nằm ở `storage/xvai_jobs/<workspace_id>/<job_id>/`, chạy bởi tiến trình `worker-cpu` tách khỏi API qua hàng đợi Redis sẵn có. Web app Next.js (Tailwind, shadcn/ui) chỉ gọi API, sinh form từ `inputs` của công thức, đọc tiến độ từng trạm qua Server-Sent Events.

**Tech Stack:** Python 3.11, FastAPI, Postgres 16, SQLAlchemy 2, Alembic, psycopg 3, argon2-cffi, Redis (đã có), boto3 (nếu chọn S3 ở mục 6); Next.js (bản ổn định mới nhất khi mở T2.9), TypeScript, Tailwind, shadcn/ui, Playwright cho test giao diện. Gói mới chờ Đăng duyệt (mục 6, dòng 1).

**Spec:** [đề-bài.md](../đề-bài.md): kiến trúc (dòng 119–151), M7 (321–325), M8 (327–330), M12 (352–357), phi chức năng (382–402), Giai đoạn 2 (423–429), câu hỏi mở 3–4 (440–445).

---

## 1. Bài toán (để Đăng kiểm mình hiểu đúng)

1. GĐ1 cho Đăng chạy công thức qua CLI và API có một khóa chung. GĐ2 biến nó thành **dịch vụ nhiều khách**: mỗi shop có tài khoản, workspace, ví credit; khách trả tiền thật.
2. Ba thứ không được sai, vì sai là mất tiền hoặc lộ dữ liệu khách: **cô lập dữ liệu**, **sổ credit**, **xác nhận giao dịch nạp**. Ba thẻ này là mức 3, có test trước, và Antigravity kiểm ở mức Extra.
3. Web app là lớp mỏng: không tự tính credit, không tự kiểm quyền; mọi kiểm tra nằm ở API để test được bằng pytest.
4. M7 (bộ lọc từ khóa sàn) là một trạm mới `compliance` giữa `script` và `tts`; M8 phần lớn đã có ở trạm `export` (GĐ1), GĐ2 chỉ làm nốt metadata nhãn AI và báo cáo.
5. Không làm ở GĐ2: worker GPU tự bật tắt và chi phí API/GPU theo job (GĐ3); thêm công thức thứ hai trở đi (GĐ3); cổng thanh toán quốc tế.
6. Tiêu chí đo được ở mục 8; "hoàn thành khi" của đề bài: người dùng tự đăng ký, nạp tiền VietQR, tạo và tải video; credit đúng; shop A không bao giờ thấy file của shop B.

## 2. Khảo sát mã (08/12/2026, commit `50adc4b` trên `main`)

| Điều cần biết | Thực tế | Ảnh hưởng tới kế hoạch |
| :--- | :--- | :--- |
| API công thức | `app/xvai/api.py`: router `/api/v1/xvai` với `verify_token` (một khóa `x-api-key` chung, `app/controllers/base.py:47`); `POST /jobs` lưu upload, `validate_inputs`, `JobContext.create(JOBS_ROOT, …)`, `_schedule` | Giữ nguyên làm cổng nội bộ cho Đăng và CLI. Web app dùng router mới `/api/app/*` có phiên đăng nhập, dùng lại `validate_inputs`, `_save_upload`, `JobContext` |
| Hàng đợi | `_schedule` gọi `task_manager.add_task(run_xvai_job, …)` của repo gốc; có Redis thì đăng ký `FUNC_MAP` | Worker tách tiến trình dùng lại đúng cơ chế này; job không mất khi khởi động lại vì nằm trong Redis (đề bài dòng 389) |
| Tiến độ | `job.json` có `stations.<tên>.status` ∈ `pending/running/done/failed/skipped` (`app/xvai/pipeline/context.py:27`) | SSE chỉ đọc `job.json`, không cần bảng tiến độ trong Postgres |
| Chạy tiếp | `POST /jobs/{id}/resume`, khóa `flock` theo job (`context.py:43`) | Sổ credit phải bám theo job chứ không theo lần chạy, để chạy tiếp không trừ lần hai |
| Ô nhập | `recipes/ban_hang_tu_clip.yaml`: kiểu `files`, `text`, `textarea`, `select`, `number`, `checkbox` | Form sinh tự động chỉ cần 6 kiểu này |
| M8 | `export` đã ghi `caption.txt`, `metadata.json`, `bao_cao.md`, nhãn AI vẽ trên hình (`plan_sales.py:134`) | Còn thiếu: nhãn AI trong metadata của file MP4, thời gian từng trạm và kết quả M7 trong báo cáo |
| M7 | Không có `config/compliance_rules.yaml`, không có trạm | Viết mới (T2.6) |
| MoviePy | Dùng trong luồng cũ của repo gốc (`app/services/video.py`, `material.py`, `voice.py`, `utils/video_effects.py`, `webui`) và `app/xvai/render/legacy_backend.py` | Gỡ hẳn đụng nhiều file của repo gốc, làm khó lấy bản vá `upstream`. Đề xuất ở mục 6, dòng 8 |
| Gói | Không có SQLAlchemy, Alembic, psycopg, argon2 trong `pyproject.toml` | Thêm ở T2.1, ghi giấy phép vào `bối-cảnh.md` |
| Đo trên GPU thuê (08/12/2026) | Xem Nhật ký trong `lộ-trình.md` | Không ảnh hưởng GĐ2; dùng cho GĐ3 |

## 3. Hợp đồng chốt trong giai đoạn này

### 3.1. Bảng Postgres (Alembic migration đầu tiên)

| Bảng | Cột chính | Ràng buộc |
| :--- | :--- | :--- |
| `users` | `id uuid`, `email citext unique`, `password_hash`, `role` ∈ `user/admin`, `locked_at`, `created_at` | Email đưa về chữ thường, NFC |
| `sessions` | `id` (token ngẫu nhiên 32 byte, lưu dạng SHA-256), `user_id`, `expires_at`, `revoked_at` | Hết hạn sau 30 ngày; đăng xuất đặt `revoked_at` |
| `workspaces` | `id uuid`, `name`, `plan` ∈ `le/thang`, `created_at` | |
| `memberships` | `user_id`, `workspace_id`, `role` ∈ `owner/member` | Khóa chính (`user_id`, `workspace_id`). Agency là người dùng có nhiều membership |
| `wallets` | `workspace_id` (khóa chính), `balance bigint` | `CHECK (balance >= 0)`; chỉ đổi trong cùng giao dịch với một dòng `credit_ledger` |
| `credit_ledger` | `id`, `workspace_id`, `delta bigint`, `kind` ∈ `topup/hold/capture/release/grant`, `job_id`, `payment_id`, `note`, `created_at` | `UNIQUE (job_id, kind)` cho `hold/capture/release`: chạy lại cũng không ghi hai lần |
| `jobs` | `id uuid` (trùng `job_id` của `JobContext`), `workspace_id`, `user_id`, `recipe_id`, `status` ∈ `queued/running/done/failed`, `credits_held`, `failure_kind` ∈ `system/user/null`, `created_at`, `finished_at` | Thư mục job: `storage/xvai_jobs/<workspace_id>/<job_id>/` |
| `payments` | `id`, `workspace_id`, `code` (mã nạp duy nhất, ví dụ `XV7K2Q9M`), `amount_vnd`, `credits`, `status` ∈ `pending/paid/expired`, `provider_tx_id unique`, `raw jsonb`, `created_at`, `paid_at` | Một giao dịch ngân hàng chỉ cộng credit một lần (`provider_tx_id unique`) |

Số credit và tiền là số nguyên (`bigint`), không dùng số thực.

### 3.2. Vòng đời credit của một job

```
tạo job ──► hold (−ước tính) ──► job xong ──► capture (0, ghi nhận) ; release (+ phần thừa nếu ước tính > thực tế)
                               └► lỗi hệ thống ──► release (+ toàn bộ)
                               └► lỗi do đầu vào ──► capture phần trạm đã chạy theo bảng giá (mục 6, dòng 4)
```

- `hold` trừ ngay khi tạo job để hai job song song không tiêu quá số dư. Số dư không đủ: `402` và không tạo job.
- Chạy tiếp từ trạm lỗi không tạo `hold` mới (ràng buộc `UNIQUE (job_id, kind)`).
- "Lỗi hệ thống" là lỗi ném ra từ trạm không phải `RecipeInputError` hay lỗi kiểm đầu vào; trạm đánh dấu bằng `failure_kind`.

### 3.3. API cho web app (`/api/app`, phiên đăng nhập bằng cookie)

| Đường dẫn | Việc | Ghi chú |
| :--- | :--- | :--- |
| `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me` | Đăng ký tạo luôn một workspace và ví 0 credit | Giới hạn 5 lần đăng nhập sai mỗi 15 phút theo email và IP |
| `GET /workspaces`, `POST /workspaces` | Danh sách, tạo workspace (agency) | |
| `GET /w/{wid}/recipes`, `GET /w/{wid}/recipes/{rid}` | Công thức, kèm `inputs` để sinh form và bảng ước tính credit | |
| `POST /w/{wid}/jobs/estimate`, `POST /w/{wid}/jobs`, `GET /w/{wid}/jobs`, `GET /w/{wid}/jobs/{id}`, `POST /w/{wid}/jobs/{id}/resume` | Ước tính, tạo, liệt kê, xem, chạy tiếp | |
| `GET /w/{wid}/jobs/{id}/events` | SSE: một sự kiện mỗi khi `job.json` đổi | Đóng khi job `done/failed` |
| `GET /w/{wid}/jobs/{id}/files/{name}` | Tải file thành phẩm (hoặc chuyển hướng tới presigned URL nếu dùng S3) | |
| `GET /w/{wid}/wallet`, `POST /w/{wid}/topups`, `GET /w/{wid}/topups/{id}` | Số dư, lịch sử; tạo lệnh nạp trả về mã nạp và ảnh QR | |
| `POST /webhooks/sepay` | Nhận giao dịch từ cổng (mục 6, dòng 3) | Không cần phiên; kiểm khóa webhook |
| `GET /admin/jobs`, `POST /admin/workspaces/{wid}/grant`, `POST /admin/users/{uid}/lock` | Quản trị tối thiểu | Chỉ `role=admin` |

Mọi đường dẫn có `{wid}` đi qua dependency `require_member(wid)`: người không thuộc workspace nhận **404** (không phải 403, để không lộ workspace có tồn tại).

## 4. Ràng buộc chung (áp cho mọi task)

- Code Python mới ở `app/xvai/` (gói con `app/xvai/saas/` cho DB, auth, credit, thanh toán), test ở `test/xvai/saas/`. Web app ở `web/`. Không sửa file của repo gốc trừ chỗ nối một dòng (đăng ký router trong `app/router.py`).
- Mọi truy vấn có dữ liệu khách nhận `workspace_id` từ `require_member`, không bao giờ từ thân request.
- Bảng giá credit, gói, thời hạn lưu, mã ngân hàng nhận tiền: file YAML ở `config/xvai/` (`bang_gia.yaml`, `thanh_toan.yaml`). Khóa webhook, chuỗi kết nối Postgres: biến môi trường, không vào `config.toml` mẫu, không vào log.
- Văn bản người dùng thấy bằng tiếng Việt; email, tên workspace đưa về NFC.
- Test Postgres chạy trên Postgres thật trong Docker (`pytest` fixture tạo database tạm), không giả lập bằng SQLite, vì ràng buộc `CHECK`, `UNIQUE`, `FOR UPDATE` phải được kiểm thật. CI thêm service `postgres:16`.
- Giao diện: đọc skill `frontend-design` trước; điện thoại trước (chiều rộng 375 px), máy tính sau.
- Mỗi thẻ một nhánh `feat/t2-<số>-<tên>` và một PR; test đỏ trước. Gói mới ghi giấy phép vào `bối-cảnh.md`.

## 5. Chỗ cần soát kỹ (Review Focus)

1. **Hai yêu cầu tạo job cùng lúc khi số dư chỉ đủ một job:** đúng một job được tạo, job kia nhận `402`. Test: `test_concurrent_jobs_never_overdraw` (T2.4).
2. **Cổng thanh toán gửi lại cùng một giao dịch (retry webhook):** credit chỉ cộng một lần. Test: `test_webhook_replay_credits_once` (T2.5).
3. **Người chuyển khoản ghi sai hoặc thiếu mã nạp, hoặc chuyển thiếu tiền:** không tự cộng credit; giao dịch nằm ở danh sách "chờ đối soát" cho admin. Test: `test_webhook_unknown_code_goes_to_review`, `test_webhook_underpaid_not_credited` (T2.5).
4. **Đoán `job_id` của shop khác qua mọi đường (xem, tải file, SSE, chạy tiếp, ước tính):** đều 404. Test: `test_isolation_matrix` chạy qua mọi đường dẫn có `{wid}` trong `app.routes` (T2.3), để route mới thêm sau cũng bị kiểm.
5. **Worker chết giữa job rồi chạy tiếp:** không trừ credit lần hai, không hoàn credit hai lần. Test: `test_resume_does_not_double_hold`, `test_release_is_idempotent` (T2.4).

## 6. Chỗ trống Đăng điền

Mỗi dòng có đề xuất; để trống cột "Đăng chốt" nghĩa là đồng ý. **Ngày 08/12/2026 Đăng đồng ý cả 10 đề xuất.**

| # | Câu hỏi | Đề xuất | Đăng chốt |
| :--- | :--- | :--- | :--- |
| 1 | Thêm gói Python: `sqlalchemy`, `alembic`, `psycopg[binary]`, `argon2-cffi`; gói web: `next`, `react`, `tailwindcss`, shadcn/ui, `@playwright/test` | Đồng ý. Giấy phép: SQLAlchemy, Alembic, argon2-cffi, Next.js, React, Tailwind, shadcn/ui MIT; psycopg LGPL-3.0 (dùng như thư viện, được); Playwright Apache-2.0; Postgres: PostgreSQL License. Kiểm lại từng dòng khi thêm | |
| 2 | Lưu file: máy chủ (đĩa) hay kho kiểu S3? | GĐ2 dùng đĩa của máy chủ sau một giao diện `Storage` (đủ cho 10–20 shop); thêm bản S3 (Cloudflare R2, boto3 Apache-2.0) khi có nhiều máy. **Không dùng MinIO**: máy chủ MinIO giấy phép AGPL-3.0, phải hỏi Đăng theo `AGENTS.md` | |
| 3 | Cổng xác nhận chuyển khoản: Sepay hay Casso? | Sepay (webhook kèm khóa trong tiêu đề `Authorization`, có tài khoản thử). Kiểm lại tài liệu webhook của Sepay khi làm T2.5 (`docs.sepay.vn`); tạo QR bằng chuẩn VietQR ngay trong máy chủ, không gửi số tài khoản ra dịch vụ ảnh QR bên ngoài | |
| 4 | Bảng giá credit | 1 credit = 1.000 đ. Một phiên bản video ≤ 30 s: 5 credit; mỗi 30 s thêm: 3 credit; bật `transcribe`: +2 credit. Lỗi do đầu vào (file hỏng, link không tải được) vẫn hoàn 100% trong GĐ2 cho đơn giản | |
| 5 | Gói nạp | 50.000 đ = 50 credit; 200.000 đ = 220 credit; 500.000 đ = 600 credit. Gói tháng (tự gia hạn) để GĐ3 | |
| 6 | Thời hạn lưu video thành phẩm (câu hỏi mở 4) | Gói lẻ 7 ngày, gói tháng 30 ngày; file trung gian 7 ngày (đề bài dòng 395) | |
| 7 | Máy chủ cho 10–20 shop dùng thử | VPS 4 nhân, 8 GB RAM, ổ 160 GB ở Việt Nam hoặc Singapore (khoảng 15–25 USD/tháng); deploy cần Đăng đồng ý từng lần | |
| 8 | Gỡ MoviePy | Đổi mặc định sang bộ dựng FFmpeg cho luồng cũ (công tắc đã có từ T1.4) và ẩn lựa chọn MoviePy khỏi web app; **giữ** code MoviePy của repo gốc tới khi lấy bản vá `upstream` lần đầu, rồi quyết xóa | |
| 9 | Email xác nhận khi đăng ký, quên mật khẩu | GĐ2 chưa gửi email (cần dịch vụ gửi thư, tốn tiền); admin đặt lại mật khẩu bằng tay. Bật khi mở rộng quá 20 shop | |
| 10 | Đặt tên miền, điều khoản sử dụng, chính sách bảo mật | Đăng tự viết hoặc nhờ người có chuyên môn pháp lý; Claude soạn khung để Đăng sửa | |

## 7. Các thẻ

| Thẻ | Tên | Mức | Làm | Kiểm (Antigravity) | Phụ thuộc |
| :--- | :--- | :--- | :--- | :--- | :--- |
| T2.1 | Postgres, migration, phiên làm việc DB | 2 | Claude (Opus) | High | — |
| T2.2 | Đăng ký, đăng nhập, phiên | 3 | Claude (Opus) | Extra | T2.1 |
| T2.3 | Workspace và cô lập dữ liệu | 3 | Claude (Opus) | Extra | T2.2 |
| T2.4 | Ví và sổ credit | 3 | Claude (Opus) | Extra | T2.3 |
| T2.5 | Nạp tiền VietQR và webhook | 3 | Claude (Opus) | Extra | T2.4 |
| T2.6 | M7: trạm `compliance` | 2 | Claude → Codex (từ khóa YAML) | High | — |
| T2.7 | M8: nhãn AI trong metadata, báo cáo đủ | 1 | Codex hoặc `lam-theo-mau` | Medium | T2.6 |
| T2.8 | Worker tách tiến trình, SSE tiến độ, dọn file | 2 | Claude (Opus) | High | T2.3 |
| T2.9 | Web app: khung, đăng nhập, workspace | 2 | Claude → Sonnet | High | T2.2 |
| T2.10 | Web app: form từ YAML, tiến độ, xem và tải video | 2 | Claude → Sonnet | High | T2.8, T2.9 |
| T2.11 | Web app: ví, nạp tiền, quản trị tối thiểu | 3 | Claude (Opus) | Extra | T2.5, T2.9 |
| T2.12 | Mặc định bộ dựng FFmpeg (mục 6, dòng 8) | 1 | Codex | Medium | — |
| T2.13 | Docker Compose, staging, nghiệm thu, mở thử | 2 | Claude | High | tất cả |

T2.6, T2.7, T2.12 không phụ thuộc phần SaaS, làm song song được (tối đa 2 việc cùng lúc vì RAM máy).

### T2.1. Postgres, migration, phiên làm việc DB

**Files:**
- Create: `app/xvai/saas/__init__.py`, `app/xvai/saas/db.py`, `app/xvai/saas/models.py`, `migrations/` (Alembic, `script_location` trỏ vào đây), `alembic.ini`
- Modify: `compose.yaml` (thêm `postgres:16`, cổng `127.0.0.1:5433`), `pyproject.toml`, `uv.lock`, `.github/workflows/ci.yml` (service postgres), `docs/xvai/bối-cảnh.md` (giấy phép)
- Test: `test/xvai/saas/conftest.py`, `test/xvai/saas/test_schema.py`

**Interfaces:**
- Produces: `get_engine() -> Engine` (đọc `XVAI_DATABASE_URL`), `session_scope() -> ContextManager[Session]`, model ORM cho mọi bảng ở mục 3.1; fixture pytest `db` (database tạm, chạy `alembic upgrade head`, xóa sau test), `make_user(db, email) -> User`, `make_workspace(db, owner) -> Workspace`.

- [ ] **Step 1: Test đỏ**

```python
def test_wallet_balance_cannot_go_negative(db, make_workspace):
    ws = make_workspace()
    with pytest.raises(IntegrityError):
        db.execute(update(Wallet).where(Wallet.workspace_id == ws.id).values(balance=-1)); db.flush()

def test_ledger_hold_unique_per_job(db, make_workspace, make_job):
    job = make_job(); add_ledger(db, job, "hold", -5)
    with pytest.raises(IntegrityError):
        add_ledger(db, job, "hold", -5); db.flush()

def test_payment_provider_tx_unique(db, make_workspace): ...   # hai payment cùng provider_tx_id -> IntegrityError
def test_migration_downgrade_then_upgrade(alembic_cfg): ...    # downgrade base rồi upgrade head không lỗi
```

- [ ] **Step 2:** `uv run pytest -q test/xvai/saas/test_schema.py` → đỏ (chưa có module).
- [ ] **Step 3:** Viết `db.py`, `models.py`, migration đầu tiên theo mục 3.1 (`citext` bật bằng `CREATE EXTENSION` trong migration).
- [ ] **Step 4:** Test xanh; `uv run pytest -q test/xvai` không vỡ test cũ; `uv run ruff check app test`.
- [ ] **Step 5:** Commit `feat(T2.1): Postgres, migration đầu tiên`.

### T2.2. Đăng ký, đăng nhập, phiên

**Files:** Create `app/xvai/saas/auth.py`, `app/xvai/saas/routes_auth.py`, `config/xvai/bao_mat.yaml` (thời hạn phiên, giới hạn đăng nhập sai); Modify `app/router.py` (một dòng `include_router`); Test `test/xvai/saas/test_auth.py`.

**Interfaces:**
- Consumes: `session_scope`, `User`, `Session` (T2.1).
- Produces: dependency `current_user(request) -> User` (401 nếu thiếu hoặc hết hạn phiên, 423 nếu tài khoản bị khóa); `hash_password(p) -> str`, `verify_password(h, p) -> bool` (argon2id); cookie tên `xv_session`, `HttpOnly`, `Secure` (trừ khi `XVAI_DEV=1`), `SameSite=Lax`.

- [ ] **Step 1: Test đỏ**

```python
def test_register_creates_workspace_and_zero_wallet(client): ...   # 201; GET /auth/me có 1 workspace, ví 0
def test_register_rejects_duplicate_email_case_insensitive(client): ...  # "A@x.vn" rồi "a@x.vn" -> 409
def test_password_stored_as_argon2(db, client): ...                 # users.password_hash bắt đầu "$argon2id$"
def test_session_token_stored_hashed(db, client): ...              # sessions.id != giá trị cookie
def test_logout_revokes_session(client): ...                        # sau logout, /auth/me -> 401 với cookie cũ
def test_login_rate_limited_after_5_failures(client): ...           # lần thứ 6 trong 15 phút -> 429
def test_locked_user_cannot_use_session(client, db): ...            # đặt locked_at -> 423
def test_password_min_length_10(client): ...                        # 9 ký tự -> 422, thông báo tiếng Việt
```

- [ ] **Step 2:** Chạy, thấy đỏ.
- [ ] **Step 3:** Viết `auth.py`, `routes_auth.py`. Giới hạn đăng nhập sai đếm bằng Redis (`INCR` + `EXPIRE`); không có Redis thì đếm trong Postgres.
- [ ] **Step 4:** Xanh; ruff sạch.
- [ ] **Step 5:** Commit.

### T2.3. Workspace và cô lập dữ liệu

**Files:** Create `app/xvai/saas/scope.py`, `app/xvai/saas/routes_jobs.py`; Test `test/xvai/saas/test_isolation.py`, `test/xvai/saas/test_jobs_api.py`.

**Interfaces:**
- Consumes: `current_user` (T2.2); `validate_inputs`, `load_recipe`, `JobContext.create`, `_save_upload`, `ingest_config` (GĐ1, `app/xvai/api.py` và `app/xvai/pipeline/`).
- Produces: dependency `require_member(wid: UUID) -> WorkspaceScope` (404 nếu không là thành viên); `WorkspaceScope.jobs_root -> Path` (= `JOBS_ROOT / str(wid)`), `WorkspaceScope.get_job(job_id) -> Job` (404 nếu job thuộc workspace khác); `create_job_in_scope(scope, recipe, form) -> Job` (dùng lại logic `create_job` của GĐ1, tách thành hàm dùng chung, không sao chép).

- [ ] **Step 1: Test đỏ**

```python
def test_isolation_matrix(client_a, client_b, job_of_a):
    """B gọi mọi route có {wid} hoặc {id} của A -> 404; lấy danh sách route từ app.routes."""
    for route in app_routes_with_workspace_param():
        r = client_b.request(route.method, route.fill(wid=job_of_a.workspace_id, id=job_of_a.id, name="v1.mp4"))
        assert r.status_code == 404, route.path

def test_b_lists_only_own_jobs(client_a, client_b, job_of_a): ...      # GET /w/{wid_b}/jobs không có job của A
def test_job_dir_is_under_workspace(db, job_of_a): ...                 # thư mục là JOBS_ROOT/<wid_a>/<job_id>
def test_agency_member_of_two_workspaces_sees_both(client_agency): ...
def test_workspace_id_in_body_is_ignored(client_b, job_of_a): ...      # gửi workspace_id của A trong form -> job vẫn thuộc B
```

- [ ] **Step 2:** Đỏ. **Step 3:** Viết `scope.py`, `routes_jobs.py`; tách phần thân `create_job` ở `app/xvai/api.py` thành hàm nhận `jobs_root` (test cũ của `/api/v1/xvai` phải còn xanh). **Step 4:** Xanh cả `test/xvai`. **Step 5:** Commit.

### T2.4. Ví và sổ credit

**Files:** Create `app/xvai/saas/credit.py`, `config/xvai/bang_gia.yaml` (theo mục 6, dòng 4); Modify `app/xvai/saas/routes_jobs.py`, `app/xvai/api.py` (`run_xvai_job` gọi `settle_job` khi job kết thúc); Test `test/xvai/saas/test_credit.py`.

**Interfaces:**
- Produces: `estimate(recipe_id: str, inputs: dict) -> int`; `hold(db, ws_id, job_id, amount) -> None` (khóa dòng ví `SELECT … FOR UPDATE`; thiếu số dư ném `InsufficientCredit`); `settle_job(db, job_id, outcome: Literal["done","system_error","input_error"], actual: int) -> None` (ghi `capture`/`release`, gọi lại nhiều lần vẫn chỉ ghi một lần); `grant(db, ws_id, amount, note, admin_id)`.

- [ ] **Step 1: Test đỏ**

```python
def test_estimate_from_yaml(): assert estimate("ban_hang_tu_clip", {"variants": 3, "duration": 30}) == 15
def test_estimate_longer_video(): assert estimate("ban_hang_tu_clip", {"variants": 1, "duration": 45}) == 8
def test_hold_deducts_immediately(db, ws_with_20): hold(db, ws.id, job, 15); assert balance(ws) == 5
def test_insufficient_returns_402(client, ws_with_5): ...                       # và không tạo thư mục job
def test_concurrent_jobs_never_overdraw(ws_with_15):                             # 2 luồng, mỗi job 15 -> đúng 1 thành công
def test_system_error_refunds_all(db, held_job): settle_job(db, j, "system_error", 0); assert balance == trước_hold
def test_done_releases_overestimate(db, held_job_15): settle_job(db, j, "done", 10); assert balance tăng 5
def test_release_is_idempotent(db, held_job): settle_job ×2 -> chỉ 1 dòng release
def test_resume_does_not_double_hold(client, failed_job): POST resume -> số dòng hold vẫn = 1
def test_ledger_sum_equals_balance(db, random_ops): ...                          # tổng delta = balance sau 200 thao tác ngẫu nhiên
```

- [ ] **Step 2:** Đỏ. **Step 3:** Viết `credit.py`; bảng giá đọc từ YAML, không có số nào viết cứng. **Step 4:** Xanh. **Step 5:** Commit.

### T2.5. Nạp tiền VietQR và webhook

**Files:** Create `app/xvai/saas/payments.py`, `app/xvai/saas/vietqr.py`, `app/xvai/saas/routes_payments.py`, `config/xvai/thanh_toan.yaml` (gói nạp, mã ngân hàng và số tài khoản nhận đặt qua biến môi trường), `test/xvai/saas/data/sepay_*.json` (payload mẫu tự soạn theo tài liệu, không phải giao dịch thật); Test `test/xvai/saas/test_payments.py`, `test/xvai/saas/test_vietqr.py`.

**Interfaces:**
- Produces: `create_topup(db, ws_id, package_id) -> Payment` (mã nạp 8 ký tự `[A-Z0-9]`, tiền tố `XV`, hết hạn sau 24 giờ); `vietqr_payload(bank_bin, account, amount, memo) -> str` (chuỗi EMVCo, CRC16-CCITT) và ảnh PNG sinh tại máy chủ; `handle_webhook(db, payload: dict) -> Literal["credited","duplicate","review","ignored"]`.

- [ ] **Step 1: Test đỏ**

```python
def test_vietqr_crc_matches_reference(): ...            # so với một chuỗi VietQR mẫu đã biết CRC (lấy từ tài liệu NAPAS, ghi nguồn trong test)
def test_topup_code_unique_and_in_memo(db, ws): ...
def test_webhook_rejects_wrong_key(client): ...          # 401, không ghi gì
def test_webhook_credits_exact_amount(client, pending_topup): ...  # "credited", ví tăng đúng số credit của gói
def test_webhook_replay_credits_once(client, pending_topup): ...   # gửi 2 lần -> lần 2 "duplicate"
def test_webhook_unknown_code_goes_to_review(client): ...
def test_webhook_underpaid_not_credited(client, pending_topup): ...
def test_webhook_outgoing_transfer_ignored(client): ...  # transferType = "out" -> "ignored"
def test_webhook_code_case_and_spacing(client, pending_topup): ... # "xv 7k2q9m" trong nội dung vẫn khớp
def test_expired_topup_goes_to_review(client, expired_topup): ...
```

- [ ] **Step 2:** Đỏ. **Step 3:** Viết theo tài liệu Sepay đọc lúc làm (ghi link và ngày đọc vào docstring). **Step 4:** Xanh. **Step 5:** Commit.
- [ ] **Step 6 (Đăng làm, tiêu tiền):** chuyển 50.000 đ thật vào tài khoản nhận, xem credit cộng trong ≤ 5 giây (tiêu chí đề bài). Ghi kết quả vào Nhật ký.

### T2.6. M7: trạm `compliance`

**Files:** Create `app/xvai/stations/compliance.py`, `config/xvai/compliance_rules.yaml` (ba nhóm theo đề bài dòng 323: khẳng định tuyệt đối, điều trị y tế, điều hướng ngoài sàn; mỗi mục: `pattern`, `group`, `replace`, `weight`); Modify `recipes/ban_hang_tu_clip.yaml` (thêm bước giữa `script` và `tts`, ô `compliance_mode` ∈ `thay_the/canh_bao`, mặc định `thay_the`); Test `test/xvai/stations/test_compliance.py`.

**Interfaces:** Consumes `ctx.data["script"]["variants"][i]["sentences"]`. Produces `ctx.data["compliance"] = {"score": int 0–100, "hits": [{"text","group","replacement"}], "mode"}` và sửa câu tại chỗ khi `thay_the`.

- [ ] **Step 1: Test đỏ** — `test_replaces_chua_khoi` ("chữa khỏi mụn" → "hỗ trợ cải thiện mụn"), `test_replaces_100_percent`, `test_detects_zalo_and_phone`, `test_warning_mode_keeps_text_and_scores`, `test_no_false_positive_on_compound` ("tốt nhất" khớp, "tốt nhất định" là cụm khác thì không), `test_nfc_input_matches` (chữ dạng NFD vẫn khớp), `test_case_preserved_at_sentence_start`, `test_score_100_when_clean`.
- [ ] **Step 2–5:** Đỏ → viết (so khớp theo ranh giới từ trên chuỗi NFC, không phân biệt hoa thường) → xanh → commit. Codex bổ sung danh sách từ khóa trong YAML, Đăng duyệt danh sách.

### T2.7. M8: nhãn AI trong metadata, báo cáo đủ

**Files:** Modify `app/xvai/render/` (thêm `-metadata comment=…` khi `ai_label`), `app/xvai/stations/export.py`, `config/xvai/bao_cao.yaml`; Test `test/xvai/stations/test_export_report.py`.

- [ ] Test đỏ: `test_mp4_metadata_has_ai_label_when_on` (đọc bằng `ffprobe -show_entries format_tags`), `test_mp4_clean_when_off`, `test_report_has_station_durations`, `test_report_has_compliance_result` → viết → xanh → commit. Chữ nhãn đọc từ YAML.

### T2.8. Worker tách tiến trình, SSE tiến độ, dọn file

**Files:** Create `app/xvai/worker.py` (lệnh `python -m app.xvai.worker`), `app/xvai/saas/routes_events.py`, `app/xvai/saas/cleanup.py`; Modify `compose.yaml` (dịch vụ `worker-cpu`, API không tự chạy job khi `XVAI_WORKER=external`); Test `test/xvai/saas/test_events.py`, `test/xvai/saas/test_cleanup.py`, `test/xvai/test_worker.py`.

- [ ] Test đỏ: `test_sse_emits_on_station_change` (đổi `job.json` → nhận sự kiện có `stations`), `test_sse_closes_when_done`, `test_sse_404_for_other_workspace`, `test_worker_settles_credit_on_finish` (gọi `settle_job`), `test_worker_restart_keeps_queued_job` (job trong Redis vẫn chạy sau khi khởi động lại worker), `test_cleanup_removes_temp_after_7_days`, `test_cleanup_keeps_output_within_plan_retention` → viết → xanh → commit.

### T2.9–T2.11. Web app

Ba thẻ này viết task chi tiết khi mở thẻ, sau khi Đăng chốt mục 6 (dòng 1, 2, 7), vì cấu trúc thư mục `web/` và bản Next.js phụ thuộc vào đó. Hợp đồng đã chốt ở mục 3.3; thẻ chỉ gọi API, không có luật nghiệp vụ.

| Thẻ | Màn hình | Test Playwright phải có |
| :--- | :--- | :--- |
| T2.9 | Đăng ký, đăng nhập, chọn workspace, khung trang (điện thoại trước) | `dang-ky-roi-vao-trang-chu`, `dang-nhap-sai-thay-thong-bao-tieng-viet`, `doi-workspace` |
| T2.10 | Danh sách công thức; form sinh từ `inputs` (6 kiểu ô); ước tính credit trước khi chạy; tiến độ từng trạm (SSE); xem video, tải từng phiên bản | `tao-job-tu-form-sinh-tu-yaml`, `thay-tien-do-tung-tram`, `tai-video-ve-may`, `thieu-credit-thay-nut-nap-tien` |
| T2.11 | Ví: số dư, lịch sử; nạp: chọn gói, hiện QR và mã nạp, tự cập nhật khi tiền về; quản trị: danh sách job lỗi, tặng credit, khóa tài khoản, giao dịch chờ đối soát | `nap-tien-hien-qr-va-ma`, `credit-tang-khi-webhook-ve` (gọi webhook giả trong test), `user-thuong-khong-vao-duoc-trang-quan-tri` |

### T2.12. Mặc định bộ dựng FFmpeg

- [ ] Test đỏ: `test_default_render_backend_is_ffmpeg` (không có khóa cấu hình thì chọn `FfmpegTimelineBackend`) → đổi mặc định trong `config.example.toml` và hàm chọn backend → bộ test đầy đủ xanh (luồng cũ chạy bằng FFmpeg) → `smoke_api.py` ĐẠT → commit. Xóa code MoviePy: theo mục 6, dòng 8.

### T2.13. Docker Compose, staging, nghiệm thu, mở thử

- [ ] `compose.yaml` có `web`, `api`, `worker-cpu`, `redis`, `postgres`; profile `vieneu`; file `compose.staging.yaml` đổi tên miền và khóa. Từ bản clone sạch: `docker compose up -d --build` rồi chạy kịch bản nghiệm thu mục 8 bằng Playwright.
- [ ] Deploy staging lên máy chủ ở mục 6, dòng 7: **hỏi Đăng trước**.
- [ ] Mở thử cho 10–20 shop (Đăng mời); ghi phản hồi vào `bối-cảnh.md`, mục "Phản hồi dùng thử".

## 8. Giai đoạn 2 xong khi (tiêu chí của đề bài, viết thành phép kiểm)

| # | Tiêu chí | Phép kiểm |
| :--- | :--- | :--- |
| 1 | Người dùng tự đăng ký và đăng nhập | Playwright `dang-ky-roi-vao-trang-chu` trên staging |
| 2 | Nạp tiền VietQR, credit cộng tự động trong 5 giây | T2.5 bước 6 (chuyển khoản thật), đo từ lúc ngân hàng báo trừ tiền tới lúc số dư đổi |
| 3 | Tạo và tải video bán hàng trên web | Playwright `tao-job-tu-form-sinh-tu-yaml` + `tai-video-ve-may`; file tải về qua `ffprobe` 1080×1920, có âm thanh |
| 4 | Credit tính đúng | `test_credit.py` xanh; `test_ledger_sum_equals_balance`; đối chiếu tay 10 job trên staging |
| 5 | Cô lập dữ liệu tuyệt đối | `test_isolation_matrix` xanh; Antigravity (Extra) thử truy cập chéo bằng tay trên staging |
| 6 | M7: từ nhạy cảm được phát hiện và thay mượt | `test_compliance.py` xanh; Đăng đọc 10 kịch bản đã thay và xác nhận câu tự nhiên |
| 7 | M8: bật nhãn có nhãn, tắt sạch; đủ file báo cáo | `test_export_report.py` xanh; xem 2 video bằng mắt |
| 8 | Tiến độ từng trạm theo thời gian thực | Playwright `thay-tien-do-tung-tram` |
| 9 | Luồng cũ dùng bộ dựng FFmpeg mặc định | T2.12 |
| 10 | Chạy bằng Docker Compose | T2.13 từ bản clone sạch |
| 11 | Mở thử cho 10–20 shop | Ghi trong `bối-cảnh.md` |

## 9. Rủi ro

| Rủi ro | Cách giảm |
| :--- | :--- |
| Webhook giả (ai đó gọi thẳng `/webhooks/sepay`) cộng credit khống | Kiểm khóa webhook; đối chiếu `provider_tx_id`; admin xem danh sách giao dịch mỗi ngày trong tuần đầu |
| Lộ dữ liệu giữa shop qua route mới thêm sau | `test_isolation_matrix` duyệt mọi route tự động |
| Máy chủ nhỏ, nhiều job cùng lúc làm đầy RAM | Giới hạn số job chạy đồng thời theo shop và toàn hệ thống trong `worker-cpu` (YAML); bộ dựng theo bước đã đo 0,94 GB mỗi job |
| Pháp lý khi thu tiền (hóa đơn, điều khoản) | Mục 6, dòng 10; Đăng hỏi người có chuyên môn trước khi mở thử có thu tiền |
| Kế hoạch lớn, kéo dài nhiều tuần | Làm theo thứ tự thẻ; mỗi thẻ một PR; ghi tiến độ vào `lộ-trình.md` sau mỗi thẻ |
