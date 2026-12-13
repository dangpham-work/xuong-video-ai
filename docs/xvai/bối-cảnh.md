# Bối cảnh dự án

Vì sao làm, đã quyết gì, còn chờ chốt gì. Đang làm gì thì xem [lộ-trình.md](lộ-trình.md). Đề bài đầy đủ ở [đề-bài.md](đề-bài.md).

## Dự án trong một đoạn

Xưởng Video AI (tên thư mục `xvai`) là web SaaS biến clip quay thô, ảnh sản phẩm và link video thành nhiều video 9:16 tiếng Việt để bán hàng trên TikTok Shop, Shopee Video, Facebook Reels, YouTube Shorts. Dự án fork từ MoneyPrinterTurbo. Sáu công thức (bán hàng từ clip, cắt livestream, edit video nói chuyện, bản địa hóa, ảnh thành video, avatar) chạy chung một đường ống: công thức YAML gọi các trạm, trạm ghi vào `job_context`, trạm lập kế hoạch xuất Timeline JSON, bộ dựng FFmpeg đọc Timeline JSON rồi xuất MP4. Lợi thế cạnh tranh nằm ở tiếng Việt: giọng tự nhiên ba miền, đọc đúng số và ký hiệu, phụ đề karaoke không tách từ ghép, kịch bản theo khung Hook, thân bài, CTA.

## Ai dùng, thế nào là thành công

| Người dùng | Thành công khi |
| :--- | :--- |
| Chủ shop nhỏ | Tải clip hoặc dán link, điền vài ô, nhận video đăng được ngay |
| Agency, KOC, Affiliate | Chạy hàng loạt cho nhiều shop, nhiều workspace, có mẫu riêng |
| Đăng (quản trị) | Thấy job lỗi, chi phí API và GPU theo từng khách, quản lý gói và tài khoản |

Tiêu chí nghiệm thu từng module (M1 đến M12) nằm trong [đề-bài.md](đề-bài.md).

## Quyết định đã chốt

Từ đề bài của Đăng (05/12/2026):
- Fork MoneyPrinterTurbo, đổi tên thành Xưởng Video AI, xóa link quảng cáo và affiliate.
- Kiến trúc công thức → trạm → `job_context` → Timeline JSON → bộ dựng FFmpeg. Bộ dựng FFmpeg chạy song song MoviePy, chuyển bằng công tắc cấu hình; gỡ MoviePy khi bộ mới qua mọi bài kiểm.
- Không xóa chức năng cũ khi chưa có bản thay chạy ổn.
- Edge TTS chỉ làm dự phòng miễn phí khi thử nghiệm.
- Lộ trình 4 giai đoạn; chỉ sang giai đoạn sau khi giai đoạn trước đạt đủ tiêu chí.

Đăng chốt ngày 05/12/2026 (đồng ý mọi đề xuất trong "Chỗ trống Đăng điền"):
- Kế hoạch Giai đoạn 0 được duyệt; repo riêng tư `dangpham-work/xuong-video-ai`.
- M10 chỉ bản địa hóa video có quyền dùng; bỏ remix chống trùng lặp và tự xóa watermark.
- Thay model phi thương mại và AGPL theo bảng giấy phép; nhân bản giọng và avatar cần người được nhân bản đồng ý; nhãn AI luôn bật với video có avatar, nhép môi, giọng nhân bản.
- CI của repo riêng chỉ giữ Ubuntu Python 3.11; bỏ job Windows, lịch chạy của `security.yml`, tự đẩy image GHCR.
- Bảng chọn model ở [phân-công.md](phân-công.md) mục 9.

Đăng chốt ngày 10/12/2026 (Kế hoạch 4, cách bán):
- Bán trên web theo gói tháng kèm credit, không làm bản cài máy. Giá ở `config/xvai/goi.yaml`.
- Gói hết hạn: credit giữ nguyên, gia hạn thì dùng tiếp.
- Có dùng thử miễn phí, mở khi khách xác nhận email.
- Khách không rành kỹ thuật dùng khóa AI của Xưởng; khách có khóa riêng mua gói rẻ hơn (mở bán sau T4.5).

Cách tổ chức repo (Claude đề xuất, Đăng duyệt cùng ngày):
- Clone tại `~/VSCODE/xvai`, từ commit `0be6677` (v1.3.11, 02/12/2026) của repo gốc.
- Tài liệu riêng của Xưởng đặt ở `docs/xvai/`, tách khỏi `docs/` của repo gốc để khi lấy bản vá từ `upstream` không bị đè.
- `AGENTS.md` ngắn, chỉ chứa luật; đề bài để riêng ở `đề-bài.md` vì đề bài dài khoảng 55 KB, nạp vào mọi phiên thì tốn context mà AI dễ bỏ sót luật.
- Code mới ở `app/xvai/`, test ở `test/xvai/`.

## Giấy phép model và thư viện

Kiểm ngày 05/12/2026 qua Hugging Face API (trọng số) và GitHub API (code). Xưởng Video AI bán credit, nên model có giấy phép phi thương mại có thể khiến Đăng bị yêu cầu gỡ dịch vụ. Thêm model hay thư viện mới thì thêm một dòng vào bảng này.

| Tên | Giấy phép | Dùng cho dịch vụ thu tiền? | Ghi chú, thay bằng |
| :--- | :--- | :--- | :--- |
| MoneyPrinterTurbo | MIT | Được | Giữ dòng bản quyền của tác giả gốc trong `LICENSE` |
| VieNeu-TTS v3 Turbo | Apache-2.0 (code và trọng số) | Được | Có nhân bản giọng, chạy CPU |
| faster-whisper; Whisper large-v3 | MIT | Được | |
| PhoWhisper | BSD-3-Clause | Được | |
| BiRefNet | MIT | Được | Thay RMBG-2.0 |
| RMBG-2.0 | CC BY-NC 4.0 | Không | Bản thương mại phải mua của BRIA |
| ProPainter | S-Lab License 1.0, phi thương mại | Không | Thay bằng chế độ STTN hoặc LAMA của `video-subtitle-remover` (giấy phép từng model cần kiểm khi làm) |
| video-subtitle-remover | Apache-2.0 | Được | Chế độ ProPainter bên trong thì theo giấy phép ProPainter |
| F5-TTS (trọng số) | CC BY-NC 4.0 | Không | Thay bằng VieNeu-TTS |
| viXTTS | Dựa trên XTTS-v2, Coqui Public Model License, phi thương mại | Không | Thay bằng VieNeu-TTS |
| FLUX.1 [dev] | FLUX.1 dev Non-Commercial | Không | |
| FLUX.1 [schnell] | Apache-2.0 | Được | |
| Wan2.2 | Apache-2.0 | Được | |
| YOLOv8 (ultralytics) | AGPL-3.0 | Rủi ro cao: dùng trong dịch vụ mạng thì phải công khai mã, hoặc mua giấy phép | Thay bằng MediaPipe |
| MediaPipe | Apache-2.0 | Được | Chưa cài; đang dùng YuNet |
| YuNet (`face_detection_yunet_2023mar.onnx`, opencv_zoo) | MIT | Được | Dò mặt cho `reframe`, để sẵn ở `resource/xvai/`. Kiểm 10/12/2026 theo file LICENSE của model |
| MuseTalk | MIT (code); trọng số ghi dùng được cho mọi mục đích | **Chưa chắc, kiểm trước khi bán** | README ghi trọng số có huấn luyện trên HDTF và phải liên hệ chủ HDTF về việc thương mại hóa; model phụ (DWPose, face-parsing, sd-vae, whisper) theo giấy phép riêng. Kiểm 10/12/2026 |
| LatentSync 1.6 | Code Apache-2.0, trọng số OpenRAIL++ | Được, kèm điều khoản cấm dùng sai mục đích | |
| Demucs | MIT | Được | |
| VideoLingo; KrillinAI | Apache-2.0 | Được | |
| pyVideoTrans | GPL-3.0 | Được nếu chỉ chạy trên máy chủ, không phát hành phần mềm | |
| auto-editor; yt-dlp | Unlicense | Được | |
| PySceneDetect | BSD-3-Clause | Được | |
| opencv-python-headless (gói phụ của PySceneDetect) | Apache-2.0; wheel đóng kèm thư viện bên thứ ba, có FFmpeg (LGPL), liệt kê ở `LICENSE-3RD-PARTY.txt` | Được | Kiểm 07/12/2026. Không dùng bản `opencv-python` đầy đủ (bỏ bằng override trong `pyproject.toml` và `requirements-security.txt`) |
| json-repair | MIT | Được | Sửa JSON hỏng từ LLM ở trạm `script`. Kiểm 07/12/2026 |
| SQLAlchemy 2.0.59; Alembic 1.20.1 | MIT | Được | Postgres cho phần SaaS (T2.1). Kiểm 08/12/2026 qua metadata gói |
| argon2-cffi 25.1.0 | MIT | Được | Băm mật khẩu argon2id (T2.2). Kiểm 08/12/2026 qua metadata gói |
| next 16.5.1, react 19.3.1 | MIT | Được | Web app `web/` (T2.9). Kiểm 08/12/2026 qua `package.json` của gói |
| tailwindcss 4.3.3 | MIT | Được | CSS của web app (T2.9) |
| qrcode 1.5.4 | MIT | Được | Vẽ mã VietQR ở trình duyệt từ `qr_payload` (T2.11) |
| @playwright/test 1.65.2 | Apache-2.0 | Được | Test giao diện (chỉ lúc phát triển, T2.9) |
| Font Be Vietnam Pro | SIL OFL 1.1 (theo Google Fonts) | Được | Chữ của web app; `next/font` tự lưu font cùng ứng dụng, trình duyệt người dùng không gọi Google |
| psycopg 3.3.9 (`psycopg[binary]`) | LGPL-3.0-only | Được: dùng như thư viện, không sửa mã | Trình điều khiển Postgres (T2.1). Kiểm 08/12/2026 |
| cryptography 50.0.2 | Apache-2.0 hoặc BSD-3-Clause (chọn một) | Được | Mã hóa khóa AI của khách bằng Fernet (T4.5). Đã có sẵn qua `pyjwt[crypto]`. Kiểm 13/12/2026 |
| Postgres 16 (image `postgres:16-alpine`) | PostgreSQL License | Được | |
| Caddy 2.10 (image `caddy:2.10-alpine`) | Apache-2.0 | Được | Reverse proxy HTTPS cho production (Kế hoạch 3) |
| pyvi | MIT | Được | |
| underthesea | Apache-2.0 | Được | |
| Be Vietnam Pro (font, có sẵn trong `resource/fonts/` của repo gốc) | SIL OFL 1.1 | Được | Font phụ đề mặc định cho giọng tiếng Việt (T0.6) |
| Charm (font, có sẵn trong `resource/fonts/` của repo gốc) | SIL OFL 1.1 (ghi trong chính file phông, bản quyền The Charm Project Authors) | Được | Phông phụ đề shop chọn được (T6.9). `UTM Kabel KT` cũng có trong thư mục nhưng chưa rõ giấy phép, không cho chọn |
| Edge TTS | Dùng dịch vụ đọc của trình duyệt Edge, không có hợp đồng | Không dùng cho khách trả tiền | Chỉ làm dự phòng khi thử nghiệm |

## Giới hạn đã biết

- **Máy của Đăng:** không có GPU NVIDIA, RAM 14 GB và thường còn trống khoảng 3–4 GB. Việc cần GPU thử trên máy thuê. Không chạy Docker của dự án này cùng lúc với Supabase của studyroom.
- **Repo gốc lớn:** `task.py` 2.200 dòng, `voice.py` 4.025 dòng, `webui/Main.py` 9.879 dòng; comment phần lớn bằng tiếng Trung. Có sẵn 287 file test và CI.
- **GitHub:** không fork được repo công khai thành repo riêng tư, nên tạo repo riêng tư mới rồi đẩy bản clone lên. Bảo vệ nhánh cho repo riêng tư cần GitHub Pro; ngày 05/12/2026 đã bật được cho `main` của `dangpham-work/xuong-video-ai` (bắt buộc check "Python 3.11 tests", cấm force-push và xóa nhánh).
- **CI của repo gốc:** chạy 2 bản Python trên Ubuntu, thêm một job Windows, `security.yml` chạy theo lịch, và `docker-ghcr.yml` đẩy image lên GHCR mỗi lần push. Ở repo riêng tư, mọi job đều tính vào hạn mức phút miễn phí, riêng job Windows tính gấp đôi.
- **Việc Claude không làm:** bộ remix chống trùng lặp (tăng tốc 1,02x, lật hình, chỉnh màu để sàn không nhận ra video trùng), và xóa watermark hay logo trên video của người khác. Mục đích của các việc này là đăng lại video của người khác mà sàn không phát hiện: vi phạm bản quyền, tài khoản shop dễ bị khóa, Đăng là người vận hành nên cũng chịu rủi ro. Phần dịch, lồng tiếng, xóa phụ đề cứng cho video người dùng có quyền dùng vẫn làm bình thường.

## Chỗ trống Đăng điền

Mỗi dòng đã có đề xuất. Đăng sửa cột "Đăng chốt" một lượt; để trống nghĩa là đồng ý với đề xuất. Ngày 05/12/2026 Đăng đồng ý cả 13 đề xuất.

| # | Câu hỏi | Đề xuất | Đăng chốt |
| :--- | :--- | :--- | :--- |
| 1 | Duyệt kế hoạch Giai đoạn 0 ([plans/2026-12-05-kế-hoạch-0-dọn-nền.md](plans/2026-12-05-kế-hoạch-0-dọn-nền.md))? | Duyệt, sau khi nhờ ứng dụng Gemini phản biện | Đồng ý (05/12/2026); làm luôn, chưa qua Gemini phản biện |
| 2 | Tạo repo riêng tư `xuong-video-ai` trên tài khoản GitHub `dangpham-work`? | Có | Đồng ý (05/12/2026) |
| 3 | M10: bỏ "remix chống trùng lặp" và tự xóa watermark, chỉ bản địa hóa video có quyền dùng, thêm ô xác nhận quyền khi dán link? | Có (xem "Giới hạn đã biết") | Đồng ý (05/12/2026) |
| 4 | Giấy phép: thay các model phi thương mại và AGPL bằng model ở cột "thay bằng" của bảng giấy phép? | Có | Đồng ý (05/12/2026) |
| 5 | Nhân bản giọng và avatar chỉ cho người đã đồng ý (chủ tài khoản, hoặc có bản ghi đồng ý)? | Có | Đồng ý (05/12/2026) |
| 6 | Nhãn AI: video thường bật hoặc tắt tùy người dùng; video có avatar, nhép môi, giọng nhân bản thì luôn bật? | Có. Kiểm lại chính sách từng sàn và quy định của Việt Nam khi làm M8 | Đồng ý (05/12/2026) |
| 7 | FPT.AI TTS: Đăng đã có API key chưa, có muốn tốn tiền thử không? | Làm code và test giả lập trước; gọi thật khi Đăng đặt key vào `.env` | Đồng ý (05/12/2026) |
| 8 | Cắt CI của repo riêng tư: chỉ giữ Ubuntu Python 3.11, tắt job Windows, tắt lịch chạy của `security.yml` và `docker-ghcr.yml`? | Có, làm ở thẻ T0.1 | Đồng ý (05/12/2026) |
| 9 | Bảng chọn model ở [phân-công.md](phân-công.md) mục 9? | Duyệt bản đề xuất | Đồng ý (05/12/2026) |
| 10 | LLM mặc định cho bản thương mại (câu hỏi mở 1 của đề bài) | Chọn khi làm trạm `script` ở Giai đoạn 1; các model đề bài liệt kê đã cũ | Đồng ý (05/12/2026) |
| 11 | Thuê GPU theo giờ hay dùng API cloud ở giai đoạn đầu (câu hỏi mở 2) | Giai đoạn 0–1 chạy CPU và API cloud; quyết định khi mở Giai đoạn 3 | Đồng ý (05/12/2026) |
| 12 | Stack web app (câu hỏi mở 3) | Next.js, Tailwind, shadcn/ui, giống studyroom để dùng lại kinh nghiệm; chốt khi mở Giai đoạn 2 | Đồng ý (05/12/2026) |
| 13 | Thời hạn lưu video thành phẩm theo gói (câu hỏi mở 4) | Chốt khi làm M12 ở Giai đoạn 2 | Đồng ý (05/12/2026) |

## Phản hồi dùng thử

(Chưa có. Ghi ở đây sau mỗi mốc giai đoạn: ai dùng, thấy gì, sửa gì.)
