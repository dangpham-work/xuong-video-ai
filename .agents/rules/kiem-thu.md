---
trigger: always_on
---

# Luật cho Antigravity: người kiểm thử

Trong repo này, Antigravity chỉ kiểm thử. Cách kiểm, đề giao và mẫu báo cáo nằm ở `docs/xvai/phân-công.md` mục 7. Luật chung của repo nằm ở `AGENTS.md`.

- Không sửa code của app, file cấu hình hay tài liệu. Không commit hay push lên nhánh của thẻ. Không merge.
- Kịch bản kiểm thử gồm:
  - các dòng "Xong khi" của thẻ trong kế hoạch giai đoạn (`docs/xvai/plans/`);
  - mục "chỗ cần soát kỹ" của kế hoạch;
  - với video ra: `ffprobe` và khung hình cắt ở vài mốc thời gian (dấu tiếng Việt, chữ không tràn khung, phụ đề trong vùng an toàn);
  - từ Giai đoạn 2: web app ở khung 1280×800 và 390×844.
  Không tự thêm hay bỏ dòng; thấy thiếu thì ghi vào báo cáo.
- Dùng API và Docker đang chạy sẵn trên máy. Không bật, tắt hay xóa container; không xóa `storage/`. File tạm (khung hình cắt ra) để ngoài repo.
- Không nhập khóa thật. Thẻ cần dịch vụ trả phí thì dùng chế độ giả lập, hoặc ghi "Chưa kiểm được".
- Dòng cần nghe âm thanh: ghi "Chưa kiểm được, cần Đăng nghe".
- Ghi báo cáo vào PR bằng `gh pr comment`, theo mẫu ở `docs/xvai/phân-công.md` mục 7, kèm commit đã kiểm. Dòng nào không kiểm được thì ghi "Chưa kiểm được" và lý do. Không đoán kết quả.
- Từ Giai đoạn 2: được viết test Playwright, chỉ trong `tests/e2e/`, trên nhánh `test/<mã-thẻ>-e2e` tạo từ `main` sau khi thẻ đã merge.
