## Thẻ

<!-- Mã và tên thẻ trong docs/xvai/lộ-trình.md, kế hoạch và các task. Ví dụ: T0.5 Chuẩn hóa tiếng Việt cho giọng đọc (Kế hoạch 0) -->

**Ai làm:** <!-- Claude | Codex | Claude → Codex, theo docs/xvai/phân-công.md mục 5 -->

## Đã làm

-

## Bằng chứng

<!-- Kết quả uv run pytest và ruff, link lần chạy CI, kết quả ffprobe, ảnh khung hình cắt từ video -->

-

## Nhìn thấy ở

<!-- Lệnh để tự chạy và đường dẫn video ra -->

## Kiểm thử của Antigravity

<!-- Link tới bình luận báo cáo của Antigravity trong PR này (docs/xvai/phân-công.md mục 7) -->

## Chưa làm hoặc rủi ro

-

## Kiểm trước khi merge (docs/xvai/quy-trình.md, mục 5)

- [ ] Test viết trước, đã thấy đỏ rồi mới xanh
- [ ] `uv run pytest -q test` và `ruff` xanh trên CI, số test không ít hơn trước
- [ ] Thẻ có video ra: smoke đạt, `ffprobe` đúng
- [ ] Tiếng Việt về NFC, phụ đề không lỗi dấu, không tràn khung
- [ ] Thư viện hay model mới đã ghi vào bảng giấy phép
- [ ] Diff không có khóa, token hay dữ liệu khách
- [ ] Antigravity đã kiểm, báo cáo không còn dòng "Không đạt"
- [ ] docs/xvai/lộ-trình.md đã cập nhật
