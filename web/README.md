# Web app của Xưởng Video AI

Next.js 16 (App Router) + Tailwind. Web app **chỉ gọi API** `/api/app/*` của FastAPI; mọi luật nghiệp vụ
(credit, quyền, thanh toán) nằm ở máy chủ. Next chuyển tiếp `/api/app/*` sang `XVAI_API_URL` (mặc định
`http://127.0.0.1:8080`) để cookie phiên đi cùng origin.

## Chạy khi phát triển
```bash
cd web
npm ci
XVAI_API_URL=http://127.0.0.1:8080 npx next dev -p 3000
```
API phải cho phép origin của web: đặt `CORS_ALLOWED_ORIGINS=http://127.0.0.1:3000` khi chạy `main.py`
(lớp chặn Origin của repo gốc trả 403 cho request trình duyệt từ origin lạ).

## Kiểm tra
- `npx eslint . && npx tsc --noEmit && npx next build`
- `XVAI_TEST_DATABASE_URL=postgresql+psycopg://… npx playwright test`: Playwright tự chạy API thử
  (`scripts/xvai/e2e_api.py`, database `<tên>_e2e` tạo lại mỗi lần) và `next dev` ở cổng 3100.
  Lần đầu cần `npx playwright install chromium`.

## Cấu trúc
- `src/app/`: các route (vỏ server mỏng, `instant = false` cho trang sau đăng nhập).
- `src/views/`: nội dung từng trang (client component).
- `src/components/`: khung trang, phiên đăng nhập, ô nhập và nút dùng chung.
- `src/lib/api.ts`: gọi API, lỗi luôn có câu tiếng Việt.
- `e2e/`: test Playwright, đặt tên theo Kế hoạch 2.
