# Quy trình làm việc

Áp dụng cho Đăng và mọi AI làm trong repo (Claude Code, Codex, Antigravity).
- Đang làm gì: [lộ-trình.md](lộ-trình.md).
- Công cụ nào làm thẻ nào, model nào, ai kiểm: [phân-công.md](phân-công.md).
- Vì sao làm: [bối-cảnh.md](bối-cảnh.md).

**Tóm tắt một dòng:** mỗi giai đoạn đi qua các bước viết kế hoạch → Gemini phản biện → Đăng duyệt → làm từng thẻ trên nhánh riêng → mở PR kèm bằng chứng → CI xanh → Antigravity kiểm thử → Đăng duyệt merge → dùng thử → ghi bài học.

## 1. Các tầng công việc

```
Giai đoạn  mốc người dùng thấy được, ví dụ "gọi API ra video tiếng Việt đọc đúng số"
└─ Kế hoạch   docs/xvai/plans/…, viết khi giai đoạn bắt đầu
   └─ Thẻ      một luồng chạy được = 1 nhánh + 1 PR (làm xong trong tối đa 1 ngày)
      └─ Task   test đỏ → code → test xanh = 1 commit
         └─ Step  một hành động kiểm được
```

Tiến độ đo bằng **luồng chạy được** (bảng cuối [lộ-trình.md](lộ-trình.md)), không đo bằng số task đã xong.

## 2. Vòng đời một giai đoạn

| Bước | Ai làm | Làm gì | Ra cái gì |
| :--- | :--- | :--- | :--- |
| 1. Mở giai đoạn | Claude | Đọc các module của đề bài mà giai đoạn dùng; tra tài liệu mới, giấy phép và giá của thư viện, model, dịch vụ | Ghi chú đầu kế hoạch; dòng mới trong bảng giấy phép |
| 2. Viết kế hoạch | Claude (skill `superpowers:writing-plans`) | Viết `docs/xvai/plans/YYYY-MM-DD-kế-hoạch-N-<tên>.md`, có ràng buộc chung, chỗ cần soát kỹ, các thẻ kèm test; ghi "Làm: Claude" hoặc "Làm: Codex" ở mỗi task theo [phân-công.md](phân-công.md) mục 4 | PR tài liệu |
| 3. Phản biện | Đăng, dùng ứng dụng Gemini | Dán file kế hoạch vào Gemini, hỏi chỗ thiếu, chỗ sai, chỗ dễ hỏng (bảo mật, tiền, đồng bộ tiếng và hình). Chỉ dán tài liệu, không dán `.env` hay `config.toml` | Nhận xét ghi vào PR kế hoạch |
| 4. Duyệt | Đăng | Đọc, sửa chỗ chưa ổn, chọn cách chạy (mục 3, bước 5) | Merge PR kế hoạch |
| 5. Làm từng thẻ | Claude, Codex; Antigravity kiểm | Làm theo mục 3 | Mỗi thẻ một PR |
| 6. Mốc giai đoạn | Đăng (và shop thử nghiệm từ Giai đoạn 2) | Dùng thử luồng thật, xem video ra | Phản hồi ghi vào [bối-cảnh.md](bối-cảnh.md) |
| 7. Rút kinh nghiệm | Claude đề xuất, Đăng duyệt | Lỗi lặp lại thành luật, hook hoặc test mới | Sửa `AGENTS.md` hoặc CI |
| 8. Cập nhật | Claude | Đổi trạng thái, chi tiết hóa thẻ của giai đoạn sau | Commit [lộ-trình.md](lộ-trình.md) |

## 3. Vòng đời một thẻ

Thẻ do nhiều công cụ cùng làm thì theo thêm [phân-công.md](phân-công.md) mục 6: thứ tự làm, mẫu bàn giao, đề giao cho Codex và Antigravity.

1. Lấy `main` mới nhất: `git switch main && git pull`.
2. Tạo nhánh cho thẻ, ví dụ `git switch -c feat/t0-5-doc-so`.
3. Làm từng task theo thứ tự trong kế hoạch. Mỗi task đi qua 4 bước: viết test, chạy thấy **đỏ**, viết code tối thiểu, chạy thấy **xanh**. Xong một task thì commit một lần.
4. Tự kiểm trước khi mở PR:
   - chạy `uv run pytest -q test` và `uv run ruff check app cli.py main.py webui test`;
   - thẻ có video ra: chạy smoke, kiểm file bằng `ffprobe`, mở video xem;
   - thẻ có giọng đọc: nghe ít nhất một video;
   - thẻ có giao diện (từ Giai đoạn 2): thử ở khung máy tính 1280px và điện thoại 390px.
5. Review:
   - Phần của Claude, theo cách Đăng chọn lúc duyệt kế hoạch:
     - **Mỗi task có người kiểm** (`superpowers:subagent-driven-development`): chắc hơn, tốn lượt hơn.
     - **Làm liền một mạch** (`superpowers:executing-plans`): soát một lần ở cuối, nhanh hơn.
   - Phần của Codex: Claude soát. Codex không soát PR vì đang dùng bản miễn phí.
6. Đẩy nhánh và mở PR theo mẫu `.github/pull_request_template.md`. PR chưa xong thì mở dạng nháp.
7. Chờ CI xanh. CI đỏ thì sửa code. Không xóa, tắt hay nới test chỉ để CI qua.
8. Antigravity kiểm thử theo [phân-công.md](phân-công.md) mục 7 và ghi báo cáo vào PR. Có dòng "Không đạt" thì sửa rồi kiểm lại.
9. Đăng duyệt, rồi tự merge hoặc bảo Claude merge, bằng **Squash and merge** để `main` có mỗi thẻ một commit.
10. Cập nhật [lộ-trình.md](lộ-trình.md): trạng thái thẻ, bảng tiến độ theo luồng, mục "Đang ở đâu".

## 4. Quy ước Git

- **Remote:** `origin` là repo riêng tư của Đăng; `upstream` là repo gốc MoneyPrinterTurbo, chỉ để lấy bản vá. Không bao giờ push lên `upstream`.
- **Tên nhánh:** `feat/<mã-thẻ>-<tên-ngắn>`, `fix/<tên>`, `docs/<tên>`, `chore/<tên>`. Chữ thường, không dấu. Ví dụ `feat/t0-7-vieneu`.
- **Commit:** `<loại>: <mô tả tiếng Việt>`. Loại gồm `feat`, `fix`, `test`, `docs`, `chore`, `refactor`.
- **Lấy bản vá từ repo gốc:** `git fetch upstream`, tạo nhánh `chore/dong-bo-upstream-<ngày>` từ `main`, `git merge upstream/main`, chạy toàn bộ test, mở PR. Xung đột ở file của repo gốc thì giữ thay đổi của repo gốc rồi nối lại phần của Xưởng; đây là lý do code mới nằm ở `app/xvai/`.
- **Không đưa lên Git:** `config.toml`, `.env*` có giá trị thật, khóa API, token, video hay dữ liệu thật của khách. Tên biến môi trường thì liệt kê trong `.env.example` hoặc `config.example.toml` (để trống giá trị).
- **Không push thẳng lên `main`.** Không `push --force` khi chưa hỏi Đăng.

## 5. "Xong" nghĩa là gì

Một thẻ chỉ được báo xong khi đánh dấu đủ các ô dưới đây. Ô nào chưa kiểm được thì ghi rõ trong PR, mục "Chưa làm hoặc rủi ro".

- [ ] Test viết trước, đã thấy đỏ rồi mới xanh.
- [ ] `uv run pytest -q test` và `ruff` xanh trên máy và trên CI; số test không ít hơn trước.
- [ ] Thẻ có video ra: smoke đạt, `ffprobe` đúng độ phân giải, có luồng âm thanh, có phụ đề.
- [ ] Văn bản tiếng Việt đã về NFC; phụ đề không lỗi dấu, không tràn khung.
- [ ] Thư viện hay model mới đã có dòng trong bảng giấy phép ở [bối-cảnh.md](bối-cảnh.md).
- [ ] Diff không có khóa, token hay dữ liệu khách.
- [ ] PR có bằng chứng (kết quả lệnh, ảnh khung hình, đường dẫn video) và mục "Nhìn thấy ở".
- [ ] Thẻ có code: Antigravity đã kiểm, báo cáo không còn dòng "Không đạt".
- [ ] [lộ-trình.md](lộ-trình.md) đã cập nhật.

## 6. Mở một phiên AI mới

1. AI tự nạp `AGENTS.md` (Claude Code nạp qua `CLAUDE.md`), rồi đọc mục "Đang ở đâu" trong [lộ-trình.md](lộ-trình.md).
2. Đăng giao thẻ cụ thể, ví dụ "làm thẻ T0.5 theo Kế hoạch 0". Giao cho Codex hay Antigravity thì dán đề giao mẫu ở [phân-công.md](phân-công.md) mục 6 và 7. Lệnh mơ hồ như "tiếp tục" thì AI nhắc lại thẻ đang làm và tiêu chí xong trước khi làm.
3. Khi phiên đã dùng quá nửa context, hoặc việc kéo dài nhiều ngày, AI ghi tiến độ vào mục "Đang ở đâu" (đã xong gì, đang vướng gì) trước khi compact hoặc mở phiên mới.
4. Chuyển giữa Claude, Codex và Antigravity không cần chép gì thêm, vì mọi thứ cần biết đều nằm trong repo. Bàn giao giữa chừng thì ghi vào PR theo mẫu ở [phân-công.md](phân-công.md) mục 6.

Những việc AI phải hỏi Đăng trước: xem `AGENTS.md`, mục "Hỏi Đăng trước khi".

## 7. Khi gặp lỗi

- **Lỗi trong code:** tìm nguyên nhân trước khi sửa (skill `superpowers:systematic-debugging`). Viết test tái hiện lỗi, rồi mới sửa.
- **Lỗi môi trường** (Docker không chạy, cổng 8080, 8501, 8000, 6379 bận, thiếu `config.toml`): chạy `docker ps`, `ss -ltnp | grep -E '8080|8501|8000|6379'`, rồi xem log job trong `storage/tasks/<id>/`.
- **Lỗi FFmpeg:** lưu nguyên lệnh và stderr vào log job; tái hiện bằng lệnh đó trên máy trước khi sửa.
- **Cùng một lỗi lặp lại lần thứ hai:** AI đề xuất một dòng luật, một hook hoặc một test để lỗi không lặp lại. Đăng duyệt rồi mới ghi.

## 8. Luật nào máy kiểm, luật nào dựa vào người

| Luật | Máy kiểm được? | Nằm ở đâu |
| :--- | :--- | :--- |
| Test và lint xanh trước khi merge | Có | CI `.github/workflows/ci.yml`, cộng bảo vệ nhánh nếu gói GitHub cho phép (xem [bối-cảnh.md](bối-cảnh.md), "Giới hạn đã biết") |
| Không đưa `config.toml`, `.env` lên Git | Có | `.gitignore` |
| Không merge khi chưa hỏi | Có, với Claude Code | Danh sách `ask` của Claude Code có `gh pr merge` |
| Không push thẳng lên `main` | Có, khi bật bảo vệ nhánh | Thẻ T0.1 |
| Không có khóa trong diff | Chưa | Hiện chỉ dựa vào soát PR. `security.yml` của repo gốc chỉ quét lỗ hổng của Docker image (Trivy), không quét bí mật. Đề xuất thêm bước quét bí mật vào CI, chờ Đăng chốt |
| Code mới nằm ở `app/xvai/` | Không | Soát PR |
| Giấy phép đã ghi vào bảng | Không | Soát PR, mục 5 |
| Hỏi Đăng trước các việc trong `AGENTS.md` | Không | `AGENTS.md` |
| Antigravity chỉ kiểm thử, không sửa code | Không | `.agents/rules/kiem-thu.md` |
| Mỗi lúc chỉ một công cụ sửa một nhánh | Không | [phân-công.md](phân-công.md) mục 4 và 8 |

Sau mỗi giai đoạn, kiểm xem luật có được làm theo thật không: đếm số PR có bằng chứng, số commit có test đi kèm. Luật nào gần như không ai làm theo thì gắn nó vào máy (hook, CI), hoặc bỏ đi.
