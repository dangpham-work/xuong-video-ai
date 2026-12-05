# AGENTS.md: xvai (Xưởng Video AI)

Luật cho mọi AI làm việc trong repo này (Claude Code, Codex, Antigravity). Chi tiết nằm ở `docs/xvai/`.

## Dự án
Fork từ MoneyPrinterTurbo v1.3.11 (giấy phép MIT, remote `upstream`). Biến clip, ảnh sản phẩm và link video thành nhiều video 9:16 tiếng Việt để bán hàng trên TikTok Shop, Shopee, Reels, Shorts. Đường ống đích: công thức YAML → các trạm → `job_context` → Timeline JSON → bộ dựng FFmpeg → MP4. Đề bài đầy đủ: `docs/xvai/đề-bài.md`.

## Đọc trước khi làm
1. `docs/xvai/lộ-trình.md`, mục "Đang ở đâu": giai đoạn và thẻ đang làm.
2. `docs/xvai/quy-trình.md`: cách làm một thẻ, Git, "xong" là gì.
3. `docs/xvai/phân-công.md`: mức khó, công cụ làm, model, người kiểm.
4. `docs/xvai/bối-cảnh.md`: đã quyết gì, chỗ chờ chốt, giấy phép.
5. Kế hoạch của giai đoạn hiện tại trong `docs/xvai/plans/`.

## Công nghệ
Python 3.11 (`uv`), FastAPI, Redis, pytest, ruff, FFmpeg. Streamlit chỉ dùng nội bộ. MoviePy đang được thay bằng bộ dựng FFmpeg. Từ giai đoạn 2: Next.js, Postgres, kho kiểu S3. Phần lớn comment của repo gốc viết bằng tiếng Trung.

## Lệnh
- `uv sync --frozen`: cài gói.
- `cp config.example.toml config.toml`: tạo cấu hình (`config.toml` đã gitignore, khóa đặt ở đây hoặc `.env`).
- `uv run python main.py`: chạy API ở http://127.0.0.1:8080, tài liệu API ở `/docs`.
- `uv run streamlit run webui/Main.py`: giao diện nội bộ.
- `uv run pytest -q test`: chạy mọi test. Chỉ phần của Xưởng: `uv run pytest -q test/xvai`.
- `uv run ruff check app cli.py main.py webui test`: kiểm lint.

## Luật của repo
- Code mới đặt ở `app/xvai/`, test ở `test/xvai/`. Sửa file của repo gốc ít nhất có thể, để còn lấy được bản vá từ `upstream`.
- Không xóa chức năng cũ khi chưa có bản thay chạy ổn; chuyển dần bằng công tắc cấu hình.
- Tên biến, hàm, file code: tiếng Anh. Chữ người dùng thấy và tài liệu: tiếng Việt.
- Mỗi trạm nhận `job_context`, có phương án dự phòng, ghi log và ghi kết quả vào `job_context`. Bộ dựng chỉ đọc Timeline JSON rồi xuất MP4, không chứa logic AI hay kịch bản.
- Prompt, từ khóa lọc, bảng giá credit, danh sách giọng, thông số mẫu dựng nằm trong file `.yaml` hoặc `.json`, không viết cứng trong code.
- Đưa văn bản về Unicode NFC trước khi so sánh, đọc giọng hay vẽ phụ đề.
- Gọi FFmpeg và công cụ dòng lệnh bằng danh sách tham số, không qua shell. Kiểm đường dẫn để chặn `../`.
- Mỗi thẻ một nhánh `feat/<mã-thẻ>-<tên-ngắn>` và một PR vào `main`. Viết test thấy đỏ trước rồi mới code. Không xóa, tắt hay nới test để cho qua.
- Không đưa khóa, mật khẩu, token hay dữ liệu khách vào code, commit, log, chat.
- Thêm model hay thư viện mới: ghi giấy phép vào bảng trong `bối-cảnh.md`. Giấy phép phi thương mại hoặc AGPL thì hỏi Đăng trước khi dùng.
- Bản địa hóa video (M10) chỉ làm với video người dùng có quyền dùng. Không làm bộ remix chống trùng lặp, không xóa watermark hay logo trên video của người khác.
- Chỉ làm trong phạm vi thẻ. Thấy vấn đề khác thì ghi vào mục "Việc phát sinh" của `lộ-trình.md`.
- Xong một thẻ thì cập nhật `lộ-trình.md`, kèm kết quả test và link PR.

## Hỏi Đăng trước khi
- merge vào `main`, hoặc push bất cứ gì lên `upstream`;
- deploy;
- tiêu tiền: API trả phí, thuê GPU, thêm dịch vụ;
- xóa dữ liệu, đổi cấu hình bảo mật;
- cài phần mềm hệ thống;
- đổi thứ tự giai đoạn, hoặc bỏ một quyết định đã ghi trong `bối-cảnh.md`.
