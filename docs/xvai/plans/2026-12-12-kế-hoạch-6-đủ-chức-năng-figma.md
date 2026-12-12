# Kế hoạch 6: Đủ các chức năng đã vẽ trên Figma

Ngày 12/12/2026. **Trạng thái:** Đăng giao việc bằng `/goal` ("hoàn thành tất cả chức năng chưa có hiện trên figma đang có"), nên làm liền không chờ duyệt plan. Mọi PR xếp chồng, **không merge vào `main`** khi Đăng chưa đồng ý.

## 1. Mục tiêu

Mọi nút và màn trên file Figma `c20xQO8gdUvFPg3q0npRbA` (trang "Máy tính" 01–17, trang "Điện thoại") bấm được và chạy thật, không chỉ là hình. Dữ liệu mẫu trên Figma (tên shop, số tiền) không chép vào code.

**Xong khi:** với mỗi khung Figma, mỗi chức năng ở bảng mục 2 có test backend (pytest, Postgres thật) hoặc Playwright, và chạy được trên máy.

**Ngoài phạm vi:** hóa đơn điện tử VAT (cần đăng ký nhà cung cấp hóa đơn, Đăng chưa có mã số thuế, nên "Xuất hóa đơn" là phiếu thu in được và file CSV); giọng miền Trung (chưa có giọng đã kiểm); thu âm trên điện thoại cũ không có `MediaRecorder` (vẫn tải file lên được).

## 2. Khung Figma và chức năng còn thiếu

| Khung | Đã có | Còn thiếu | Thẻ |
| :--- | :--- | :--- | :--- |
| 03 Tổng quan | Số dư, danh sách job (chỉ ngày giờ, trạng thái) | Thả clip hoặc dán link ngay ở trang chủ; "Đang làm" có trạm x/y; "Cần bạn xem" (kịch bản chờ duyệt, job lỗi chạy tiếp, video sắp hết hạn); "Video mới xong" có ảnh bìa | T6.4 |
| 04 Chọn loại video | Danh sách công thức | "Dùng lại mẫu đã lưu" | T6.6 |
| 05 Tạo video | Form sinh từ YAML, ước tính credit | "Lưu thành mẫu"; tốc độ giọng; mặc định bật duyệt kịch bản | T6.1, T6.6 |
| 06 Duyệt kịch bản | Không có | Job dừng sau trạm kiểm từ khóa; sửa từng câu, thay cụm bị quét, điểm an toàn, viết lại cả ba, nghe thử, bấm "Dựng video" mới chạy tiếp | T6.1 |
| 07 Đang dựng | Trạm theo thời gian thực | Hủy và hoàn credit khi đang chạy; nhật ký; email báo xong | T6.3 |
| 07b Trạm bị lỗi | Chạy tiếp, hủy và hoàn | Đổi giọng khác rồi chạy tiếp | T6.3 |
| 08 Video đã xong | Xem, tải từng bản | Tải cả bộ (zip); caption và hashtag có nút chép; file kèm (ảnh bìa, phụ đề ASS, báo cáo); ngày hết hạn; "Tạo bản mới từ video này"; "Sửa nhanh" (đổi câu mở đầu, giá, lời) | T6.2, T6.5 |
| 09 Thư viện video | Không có | Tìm theo tên sản phẩm, lọc theo loại, "Sắp hết hạn", chọn nhiều để tải hoặc xóa | T6.4 |
| 10 Sản xuất hàng loạt | Không có | Chọn nhiều sản phẩm, thiết lập chung, chỉnh từng dòng, nhập Excel/CSV, tải file mẫu, chạy tất cả | T6.7 |
| 11 Giọng đọc | Giọng riêng (tải file) | Lọc miền và giới tính; câu nghe thử tự sửa; nghe thử; "Dùng giọng này" làm mặc định; thu âm ngay trên web | T6.8 |
| 12 Cài đặt shop | Logo, màu, câu kêu gọi, giọng và kiểu dựng mặc định | Thành viên và vai trò (chủ shop, dựng video, chỉ xem và tải), mời qua email; phông chữ phụ đề; chế độ từ khóa mặc định | T6.9 |
| 13 Ví và VietQR | Nạp, gói, lịch sử | Biểu đồ credit đã dùng 14 ngày; xuất hóa đơn (phiếu thu in được, CSV lịch sử) | T6.10 |
| 14 Quản trị kinh doanh | Chi phí theo job, đối soát | Chọn hôm nay/7/30 ngày; doanh thu, chi phí, lãi gộp, video lỗi; biểu đồ theo ngày; lãi theo khách; máy GPU (trạng thái, tắt máy) | T6.11 |
| 15–17 API, MCP | REST, khóa, webhook | Máy chủ MCP `/mcp` với 4 công cụ | T6.12 |
| Thanh menu | "Công cụ" xổ xuống | Menu đủ mục: Tổng quan, Tạo video, Hàng loạt, Thư viện, Giọng đọc, Ví credit, Cài đặt shop, API & MCP; sửa trùng `key` (việc phát sinh T4.3) | T6.13 |

## 3. Thẻ

Mỗi thẻ: nhánh `feat/t6-<số>-<tên>`, test đỏ trước, PR xếp chồng lên thẻ trước (thẻ đầu xếp trên #57).

### T6.1 Duyệt kịch bản
- Trạm mới `review` (sau `compliance`, trước `tts`) trong các công thức có trạm `script`. Ô `review_script` (mặc định bật trên web; API đối tác luôn tắt để job không treo chờ người).
- Chưa duyệt thì bộ chạy dừng, `job.json` ghi `data.review.waiting = true`, Postgres ghi trạng thái `review` (migration thêm giá trị vào CHECK). Credit vẫn giữ như job đang chạy.
- API: `GET/PUT /w/{wid}/jobs/{id}/script` (sửa câu mở đầu, thân, kêu gọi, caption, hashtag; kiểm độ dài bằng `SalesScript`; soát từ khóa lại, trả điểm và các cụm kèm gợi ý thay), `POST .../script/approve` (chạy tiếp), `POST .../script/rewrite` (viết lại từ đầu, dừng lại chờ duyệt).
- Ô tốc độ giọng `voice_speed` (0,8–1,3) truyền vào trạm `tts`.
- Job chờ duyệt quá `failed_refund_hours` thì tự hủy và hoàn credit như job lỗi.

### T6.2 Sửa nhanh
- `POST /w/{wid}/jobs/{id}/quick-edit`: job đã xong, sửa câu mở đầu, lời, kêu gọi, giá; đặt lại các trạm từ `tts` trở đi rồi dựng lại. Không trừ thêm credit; tối đa số lần trong `config/xvai/sua_nhanh.yaml`.
- Web dùng chung trình sửa kịch bản với T6.1.

### T6.3 Hủy khi đang chạy, đổi giọng, nhật ký, email
- `POST .../cancel` nhận cả job đang chờ hoặc đang chạy: ghi dấu hủy, bộ chạy dừng trước trạm kế tiếp, hoàn 100% credit.
- `POST .../resume` nhận `voice` tùy chọn (kiểm như lúc tạo job) để đổi giọng khi trạm đọc giọng lỗi.
- Nhật ký trên trang job lấy từ giờ xong và ghi chú của từng trạm.
- Job web xong thì gửi email cho người tạo (dùng `mailer`; không có SMTP thì bỏ qua).

### T6.4 Thư viện và Tổng quan
- `GET /w/{wid}/jobs` trả thêm: tên sản phẩm, tên công thức, tiến độ trạm, số video, ảnh bìa, hạn lưu; lọc `q`, `recipe`, `expiring`.
- `DELETE /w/{wid}/jobs/{id}`: xóa job không còn chạy (job chưa quyết toán thì hoàn credit trước).
- Trang Thư viện; trang chủ theo khung 03, thả clip ở trang chủ thì mở form "Bán hàng từ clip thật" với clip đã chọn.

### T6.5 Trang video đã xong
- `GET .../archive` tải zip các file đầu ra; trạm `export` chép phụ đề `.ass` ra `output/`.
- Caption, hashtag, nút chép; file kèm; ngày hết hạn.
- "Tạo bản mới từ video này": form điền sẵn ô nhập của job cũ, dùng lại clip đã tải lên (còn trong hạn lưu file gốc) qua ô `source_job`.

### T6.6 Mẫu đã lưu
- Bảng `form_templates` (tên, công thức, ô nhập không gồm file). CRUD trong workspace. Nút "Lưu thành mẫu" ở form, "Dùng lại mẫu đã lưu" ở trang chọn loại video.

### T6.7 Sản xuất hàng loạt
- `POST /w/{wid}/batch`: danh sách sản phẩm và thiết lập chung (kiểu dựng, giọng, số phiên bản, độ dài), mỗi dòng ghi đè kiểu dựng và giọng; tạo một job `ban_hang_tu_clip` cho mỗi sản phẩm, ảnh sản phẩm làm clip. Hết credit giữa chừng thì dừng và báo đã tạo bao nhiêu.
- `POST /w/{wid}/products/import`: nhập CSV hoặc XLSX (đọc bằng thư viện chuẩn, giới hạn dung lượng giải nén), `GET .../products/import-template.csv`.

### T6.8 Giọng đọc
- `config/xvai/giong_doc.yaml`: giới tính, miền của giọng có sẵn. `POST /w/{wid}/voices/preview` đọc thử câu ngắn (giới hạn ký tự và số lần mỗi giờ). "Dùng giọng này" ghi `default_voice` của hồ sơ shop. Thu âm bằng `MediaRecorder`.

### T6.9 Thành viên, phông chữ, từ khóa mặc định
- Vai trò `owner`, `member` (dựng video), `viewer` (chỉ xem và tải). Người xem không tạo, sửa, xóa, nạp được (kiểm ở mọi route ghi). Chỉ chủ shop mời, đổi vai trò, gỡ thành viên.
- Bảng `invites` (email, vai trò, mã băm, hạn 7 ngày). Người được mời đăng nhập đúng email rồi bấm link để vào shop.
- Hồ sơ shop thêm `subtitle_font` (chỉ phông có giấy phép OFL trong `resource/fonts`) và `compliance_mode`.

### T6.10 Ví
- `GET /w/{wid}/wallet/usage?days=14`; `GET /w/{wid}/wallet/export.csv`; trang phiếu thu cho từng lần thanh toán đã nhận, in ra PDF bằng trình duyệt.

### T6.11 Quản trị kinh doanh
- `GET /api/admin/business?days=1|7|30`: tổng doanh thu, chi phí, lãi gộp, video lỗi, chuỗi theo ngày, lãi theo shop. `GET/POST /api/admin/gpu` xem trạng thái và tắt máy GPU.

### T6.12 Máy chủ MCP
- `POST /mcp` (JSON-RPC 2.0, Streamable HTTP dạng trả JSON, không giữ phiên): `initialize`, `tools/list`, `tools/call` với `get_balance`, `list_recipes`, `create_video_job` (link video, không nhận file), `get_job`. Xác thực bằng khóa API như REST, cùng giới hạn job. Next.js thêm rewrite `/mcp`. Viết tay, không thêm thư viện.

### T6.13 Thanh menu và điện thoại
- Menu đủ mục ở mục 2; trên điện thoại thành thanh dưới. Playwright ở 390 px và 1440 px.

## 4. Cách kiểm chung
- `uv run pytest -q test/xvai` (có `XVAI_TEST_DATABASE_URL` trỏ Postgres `xvai-pg-test` cổng 5433), `uv run ruff check app test`, `npm run lint`, `npm run build`, Playwright các trang mới.

## 5. Tiến độ

| Thẻ | Nhánh | PR | Trạng thái |
| :--- | :--- | :--- | :--- |
| T6.1, T6.2, T6.3 | feat/t6-1-duyet-kich-ban | [#58](https://github.com/dangpham-work/xuong-video-ai/pull/58) | ✅ code xong, chưa merge; gộp một PR vì cùng sửa trang job và bộ chạy |
| T6.4 | feat/t6-4-thu-vien | [#59](https://github.com/dangpham-work/xuong-video-ai/pull/59) | ✅ code xong, chưa merge; thư viện, Tổng quan, menu đủ mục |
| T6.5 | feat/t6-5-video-xong | [#60](https://github.com/dangpham-work/xuong-video-ai/pull/60) | ✅ code xong, chưa merge; trang video đã xong, tải cả bộ, tạo bản mới |
| T6.6 | feat/t6-6-mau-da-luu | [#61](https://github.com/dangpham-work/xuong-video-ai/pull/61) | ✅ code xong, chưa merge; mẫu đã lưu |
| T6.7 | feat/t6-7-hang-loat | [#62](https://github.com/dangpham-work/xuong-video-ai/pull/62) | ✅ code xong, chưa merge; hàng loạt, nhập CSV/XLSX |
| T6.8 | feat/t6-8-giong-doc | [#63](https://github.com/dangpham-work/xuong-video-ai/pull/63) | ✅ code xong, chưa merge; Đăng điền miền, giới tính giọng ở `giong_doc.yaml` |
| T6.9 | feat/t6-9-thanh-vien | [#64](https://github.com/dangpham-work/xuong-video-ai/pull/64) | ✅ code xong, chưa merge; phân quyền, nhờ Đăng soát kỹ |
| T6.10 | feat/t6-10-vi | [#65](https://github.com/dangpham-work/xuong-video-ai/pull/65) | ✅ code xong, chưa merge; Đăng điền người bán ở `vi.yaml`; không phải hóa đơn VAT |
| T6.11 | feat/t6-11-quan-tri | [#66](https://github.com/dangpham-work/xuong-video-ai/pull/66) | ✅ code xong, chưa merge |
| T6.12 | feat/t6-12-mcp | [#67](https://github.com/dangpham-work/xuong-video-ai/pull/67) | ✅ code xong, chưa merge; kèm sửa lỗi T6.1 ở API đối tác |
| T6.13 | feat/t6-13-menu | [#68](https://github.com/dangpham-work/xuong-video-ai/pull/68) | ✅ code xong, chưa merge |

Kiểm tra trên nhánh trên cùng (`feat/t6-13-menu`, gồm cả chồng), 12/12/2026: `uv run pytest -q test/xvai` 1055 passed, 6 skipped;
ruff sạch; `npx tsc`, `npx eslint src e2e` sạch; Playwright 37 passed; `npm run build` đạt. Các PR xếp chồng #58 → #68 trên #57; merge theo thứ tự.
