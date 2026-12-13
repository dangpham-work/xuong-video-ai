# Kế hoạch 4: Bán phần mềm theo gói tháng

Ngày 10/12/2026. **Trạng thái: Đăng duyệt 10/12/2026.** Đợt 1 (T4.1, T4.2, T4.7) đã viết xong, chờ merge. Đợt 2: T4.3 (#56), T4.4 (#57) xong code; T4.6 xong code 13/12/2026 (màn thiết lập, menu đã làm ở T6.13). Đợt 3: T4.5 xong code 13/12/2026, gói Tự có khóa đã bật `selling: true` trong `goi.yaml`; T4.8 nghiệm thu chờ deploy.

## 1. Mục tiêu

Khách mua gói trên web, điền thông tin shop một lần, rồi dùng được đủ tính năng của gói.

Đăng đã chốt (10/12/2026):
- Bán trên web, không làm bản cài máy.
- Thu theo **gói tháng kèm credit**, hết thì nạp thêm.
- Khách điền: thông tin shop, sản phẩm đang bán, khóa AI riêng.
- Khách không rành kỹ thuật có gói riêng, dùng khóa AI của Đăng.

**Xong khi** một người mới tự làm hết, không cần Đăng giúp:
1. Đăng ký, chọn gói, chuyển khoản, gói tự mở và credit tự cộng.
2. Điền 4 bước thiết lập, có thể bỏ qua bước không bắt buộc.
3. Chọn sản phẩm đã lưu, bấm tạo, nhận video có logo, màu, câu kêu gọi của shop mình.
4. Với gói tự có khóa: kịch bản được viết bằng khóa của khách, không dùng khóa của Đăng.
5. Gói hết hạn: không tạo được video mới, vẫn vào xem và tải video cũ; gia hạn thì dùng lại ngay, credit còn nguyên.

**Ngoài phạm vi:** sản xuất hàng loạt, duyệt kịch bản, mời thành viên, tự trừ tiền hằng tháng (VietQR không hỗ trợ), bản cài máy, gói nhiều shop.

## 2. Đã có và còn thiếu

| Phần | Hiện trạng | Việc cần làm |
| :--- | :--- | :--- |
| Tài khoản, ví, VietQR, webhook Sepay | Có, đã có test | Dùng lại cho mua gói |
| Gói tháng | Cột `plan` chỉ ảnh hưởng thời hạn lưu video; không có cách mua, không có ngày hết hạn | T4.1 |
| Quên mật khẩu | **Không có** | T4.2 |
| Logo, màu, câu kêu gọi của shop | Bộ dựng chưa nhận | T4.3 |
| Danh sách sản phẩm | Không có, mỗi lần phải gõ lại | T4.4 |
| Khóa AI riêng | Không có; `_generate_response` của repo gốc đã nhận `app_config` nên cắm vào được | T4.5 |
| Màn thiết lập, trang giới thiệu, bảng giá | Mới có trên Figma | T4.6, T4.7 |

## 3. Các gói (Đăng đồng ý giá 10/12/2026)

| Gói | Giá một tháng | Credit kèm | Khoảng số video 30 giây | Khóa AI |
| :--- | :--- | :--- | :--- | :--- |
| Trọn gói Khởi đầu | 199.000đ | 240 | 48 | Của Xưởng |
| Trọn gói Bán chạy | 499.000đ | 650 | 130 | Của Xưởng |
| Tự có khóa Khởi đầu | 179.000đ | 240 | 48 | Của khách |
| Tự có khóa Bán chạy | 449.000đ | 650 | 130 | Của khách |

**Vì sao gói tự có khóa chỉ rẻ hơn khoảng 10%:** `chi_phi.yaml` ước tính một lần viết kịch bản tốn 0,002 USD, khoảng 51đ, trong khi một job 3 video thu 15 credit. Chi phí lớn là máy chủ dựng video, đọc giọng và GPU, khách mang khóa riêng thì Đăng vẫn trả. Giảm sâu cho nhóm này thì Đăng mất doanh thu mà gần như không bớt được chi phí. Số 0,002 USD là ước tính, cần thay bằng hóa đơn thật.

Luật gói:
- Một gói dùng cho một shop, 30 ngày tính từ lúc tiền về. Gia hạn sớm thì cộng dồn ngày.
- Credit không mất khi hết hạn, nhưng phải có gói còn hạn mới dùng được.
- Nạp lẻ 50k, 200k, 500k vẫn giữ để mua thêm.
- Mọi gói có cùng các loại video đang mở bán. Nhân vật ảo vẫn ẩn tới khi có GPU và rõ giấy phép MuseTalk.

## 4. Các thẻ

Mỗi thẻ một nhánh, một PR, viết test thấy đỏ trước.

### T4.1 Mua gói và hạn dùng
- **File:** `config/xvai/goi.yaml` (mới), migration `0004`, `saas/models.py`, `saas/plans.py` (mới), `saas/payments.py`, `saas/routes_payments.py`, `saas/routes_jobs.py`, `saas/cleanup.py`, `web/src/views/Wallet.tsx`.
- **Dữ liệu:** `workspaces` thêm `plan_id`, `plan_expires_at`; `payments` thêm `plan_id` (có giá trị là mua gói, trống là nạp lẻ).
- **Luồng:** webhook nhận đủ tiền thì trong cùng một giao dịch database: đánh dấu đã trả, gia hạn gói, cộng credit. Tạo job khi gói hết hạn trả 402 kèm lời nhắn gia hạn. Job đang chạy lúc hết hạn vẫn chạy xong.
- **Kiểm:** webhook gửi trùng chỉ gia hạn một lần; gia hạn sớm cộng dồn; hết hạn chặn tạo job nhưng vẫn tải được video; chuyển thiếu tiền vào mục đối soát.

### T4.2 Xác nhận email, dùng thử và đặt lại mật khẩu
- **Đổi so với bản nháp:** Đăng chọn có dùng thử và xác nhận email, nên link đặt lại mật khẩu gửi qua email luôn, không cần quản trị viên gửi Zalo.
- **File:** migration `0004` (chung với T4.1), `saas/mailer.py` (mới), `saas/auth.py`, `saas/routes_auth.py`, `web/src/views/EmailPages.tsx` (mới).
- Link dùng một lần: xác nhận email 48 giờ, đặt lại mật khẩu 30 phút. Database chỉ lưu bản băm của mã.
- Xác nhận email lần đầu thì mở dùng thử 7 ngày kèm 15 credit, mỗi hộp thư một lần (`goi.yaml`, mục `trial`).
- **Kiểm:** link dùng lại hoặc quá hạn bị từ chối; đổi xong thì mọi phiên cũ bị đăng xuất.

### T4.3 Hồ sơ shop, tự áp vào video
- **File:** migration mới, `saas/routes_shop.py` (mới), `stations/plan_sales.py`, `render/` (lớp logo), `config/xvai/ass_styles.yaml`, `web/src/views/ShopSettings.tsx` (mới).
- Khách điền: tên shop, ngành hàng, logo PNG hoặc JPG, màu chính, câu kêu gọi, giọng và kiểu dựng mặc định.
- Lúc tạo job, hồ sơ được chép vào `job_context`; trạm lập kế hoạch ghi vào Timeline JSON. Bộ dựng chỉ đọc Timeline, đúng luật repo.
- **Kiểm:** dựng thật bằng FFmpeg, trích khung hình xem logo và màu; shop không điền gì vẫn ra video như cũ; file giả dạng ảnh bị từ chối; màu quá nhạt thì chữ tự đổi sang màu đọc được.

### T4.4 Danh sách sản phẩm
- **File:** migration mới, `saas/routes_products.py` (mới), `saas/routes_jobs.py`, `web/src/views/Products.tsx` (mới), `web/src/views/RecipeForm.tsx`.
- Lưu tên, giá, điểm nổi bật, tối đa 5 ảnh. Ở form tạo video, chọn sản phẩm thì các ô tự điền, vẫn sửa được.
- **Kiểm:** shop A không đọc, sửa, dùng được sản phẩm của shop B; xóa sản phẩm không làm hỏng video đã tạo.

### T4.5 Khóa AI của khách
- **File:** migration mới, `saas/ai_keys.py` (mới), `saas/routes_shop.py`, `stations/script.py`, `stations/highlights.py`, `stations/localize.py`, `web/src/views/ShopSettings.tsx`.
- Chỉ nhận Gemini và OpenAI, địa chỉ máy chủ cố định. Không cho khách nhập địa chỉ riêng, để không ai lợi dụng máy chủ gọi vào mạng nội bộ (SSRF).
- Khóa mã hóa bằng `cryptography` (Fernet), khóa gốc ở biến môi trường `XVAI_KEYS_SECRET`. Web chỉ hiện 4 ký tự cuối. Khóa không ghi vào `job.json`, log hay thông báo lỗi.
- Nút "Kiểm tra khóa" gọi thử trước khi lưu. Khóa hỏng giữa chừng thì dùng kịch bản mẫu và báo khách, **không** âm thầm dùng khóa của Đăng.
- **Kiểm:** tìm khóa giả trong toàn bộ thư mục job và log, phải không thấy; gói trọn gói dùng khóa của Xưởng; gói tự có khóa không bao giờ chạm khóa của Xưởng.

### T4.6 Thiết lập 4 bước và giao diện mới
- **File:** `web/src/app/globals.css`, `web/src/components/Shell.tsx`, `ui.tsx`, `web/src/views/Setup.tsx` (mới), `WorkspaceHome.tsx`.
- Bước 1 shop, bước 2 sản phẩm đầu tiên, bước 3 giọng đọc, bước 4 khóa AI (chỉ hiện với gói tự có khóa). Thoát giữa chừng, lần sau vào tiếp đúng bước.
- Thanh menu và màn Tổng quan theo Figma. Chỉ đưa lên menu những mục đã chạy được.
- **Kiểm:** Playwright ở 390 px và 1440 px.

### T4.7 Trang giới thiệu và bảng giá
- **File:** `web/src/app/page.tsx`, `web/src/views/Landing.tsx` (mới).
- Bảng giá đọc từ `goi.yaml` qua API, không viết cứng. Không ghi tính năng chưa có: hàng loạt, duyệt kịch bản, giọng miền Trung (chưa kiểm).
- **Kiểm:** Playwright đi từ trang giới thiệu tới màn chọn gói.

### T4.8 Nghiệm thu
- Chạy trọn 5 tiêu chí ở mục 1 bằng Docker từ bản clone sạch, webhook giả lập, một job thật cho mỗi loại gói. Cập nhật `hướng-dẫn-triển-khai.md`, `bối-cảnh.md` (dòng giấy phép `cryptography`: Apache-2.0 hoặc BSD-3-Clause) và `lộ-trình.md`.

## 5. Thứ tự và đợt bán

| Đợt | Thẻ | Sau đợt này |
| :--- | :--- | :--- |
| 1 | T4.1, T4.2, T4.7 | Bán được gói Trọn gói |
| 2 | T4.3, T4.4, T4.6 | Khách điền thông tin một lần, video mang nhận diện riêng |
| 3 | T4.5, T4.8 | Bán thêm gói Tự có khóa |

## 6. Chỗ trống Đăng điền

Để trống nghĩa là đồng ý với đề xuất.

| # | Câu hỏi | Đề xuất | Đăng chốt |
| :--- | :--- | :--- | :--- |
| 1 | Giá và credit của 4 gói | Như bảng mục 3 | Đồng ý (10/12/2026) |
| 2 | Hết hạn gói thì credit còn lại ra sao | Giữ nguyên, gia hạn thì dùng tiếp | Đồng ý (10/12/2026) |
| 3 | Có cho dùng thử miễn phí không | Chưa. Đăng tự tặng credit ở trang quản trị cho 10–20 shop đầu, vì chưa xác minh email nên dễ bị tạo nhiều tài khoản | **Có dùng thử**, kèm xác nhận email (10/12/2026). Mức 7 ngày, 15 credit là đề xuất, chờ Đăng chốt |
| 4 | Thứ tự 3 đợt ở mục 5 | Đồng ý | |
| 5 | Chuyển repo GitHub về riêng tư | Có, trước khi bán (xem mục 7) | Đăng sẽ tự chuyển sau (10/12/2026) |

## 7. Rủi ro

- **Repo đang công khai** (kiểm 10/12/2026 bằng `gh repo view`), khác với quyết định "repo riêng tư" trong `bối-cảnh.md`. Ai cũng xem được code và bảng giá. Đổi lại riêng tư là quyền của Đăng; CI sẽ tính vào hạn mức phút.
- **Mất `XVAI_KEYS_SECRET`** thì mọi khóa khách đã lưu không đọc lại được, khách phải nhập lại. Sao lưu riêng, không để cùng bản sao lưu database.
- **Công suất:** tài liệu triển khai đo khoảng 15 job một giờ cho mỗi worker 4 nhân. Nhiều khách chạy cùng lúc sẽ phải xếp hàng.
- **Thư rác:** chưa giới hạn số lần đăng ký theo địa chỉ IP (API chỉ thấy IP của container web), nên người xấu có thể bắt hệ thống gửi nhiều thư xác nhận tới địa chỉ lạ. Nên thêm giới hạn ở Caddy hoặc CAPTCHA trước khi quảng cáo rộng.
- **Pháp lý:** bán gói thu tiền cần đăng ký kinh doanh, hóa đơn và điều khoản hoàn tiền; xem `hướng-dẫn-triển-khai.md` mục 7.
