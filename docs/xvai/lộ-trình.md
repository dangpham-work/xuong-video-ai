# Lộ trình theo giai đoạn

File này luôn được cập nhật: sửa mỗi khi xong một thẻ hoặc đổi kế hoạch.
- Cách làm một thẻ: [quy-trình.md](quy-trình.md).
- Thẻ nào khó mức nào, công cụ nào làm, model nào, ai kiểm: [phân-công.md](phân-công.md).
- Vì sao làm và đã quyết gì: [bối-cảnh.md](bối-cảnh.md).

## Đang ở đâu

| | |
| :--- | :--- |
| Giai đoạn hiện tại | **Giai đoạn 2: Web app và MVP thương mại** ([Kế hoạch 2](plans/2026-12-08-kế-hoạch-2-web-app-và-mvp.md), Đăng duyệt 08/12/2026) |
| Đã xong | Giai đoạn 1 ✅ (13/13 tiêu chí, #27); Giai đoạn 0 (code đã merge, còn T0.4); Kế hoạch 1 (#11); T1.1–T1.12 (#24); gói trạm, hướng dẫn nvenc, timeout CI 45 phút (#26); toàn bộ test 4.467 đạt; tiêu chí 7 (link YouTube thật) và 9 (Đăng nghe) đạt |
| Đang làm thêm | Giai đoạn 3 mở sớm theo yêu cầu của Đăng (10/12/2026): [Kế hoạch 3](plans/2026-12-10-kế-hoạch-3-đủ-6-công-thức.md), code đủ 6 công thức bản CPU; đưa lên bán theo [hướng dẫn triển khai](hướng-dẫn-triển-khai.md) |
| Bán theo gói | [Kế hoạch 4](plans/2026-12-10-kế-hoạch-4-bán-theo-gói.md), Đăng duyệt 10/12/2026. Đợt 1 (T4.1 gói tháng, T4.2 email và dùng thử, T4.7 trang giới thiệu) xong code ([#46](https://github.com/dangpham-work/xuong-video-ai/pull/46)), chờ merge. Đợt 2: T4.3 hồ sơ shop xong code ([#56](https://github.com/dangpham-work/xuong-video-ai/pull/56), xếp trên #51); T4.4 danh sách sản phẩm xong code ([#57](https://github.com/dangpham-work/xuong-video-ai/pull/57), xếp trên #56). Đợt 2–3 (13/12/2026): T4.5 khóa AI của khách và T4.6 màn thiết lập 4 bước xong code, PR xếp trên #68; gói Tự có khóa mở bán. T4.8/T5.8 diễn tập nghiệm thu trên Docker từ bản clone sạch: `nghiem_thu_api.py` 11/11, Playwright vào stack 37 đạt, 4 bỏ qua có lý do; sửa image web thiếu `public/` (`/llms.txt` 404). Còn chạy thật trên máy chủ và khóa AI thật của khách |
| Đủ chức năng Figma | [Kế hoạch 6](plans/2026-12-12-kế-hoạch-6-đủ-chức-năng-figma.md): code xong 13/13 thẻ T6.1–T6.13, PR xếp chồng [#58](https://github.com/dangpham-work/xuong-video-ai/pull/58) → [#68](https://github.com/dangpham-work/xuong-video-ai/pull/68), chưa merge. Test trên nhánh trên cùng: pytest `test/xvai` 1055 đạt, 6 bỏ qua; Playwright 37/37; `npm run build` đạt (12/12/2026). Cần Đăng: soát #64 (phân quyền), điền `giong_doc.yaml` và `vi.yaml` |
| Thẻ đang làm | Code GĐ2 đủ 13/13 thẻ, đã merge (#29–#41); chờ các bước cần Đăng |
| Việc tiếp theo | Đăng: máy chủ và tên miền để deploy staging (T2.13, điền `.env` theo `compose.staging.yaml`); chuyển khoản thật (T2.5 bước 6); đọc 10 kịch bản M7, xem 2 video M8; mở thử 10–20 shop; Terminate pod RunPod `drhxn9iv90610v`; T0.4 |
| Kế hoạch | [Kế hoạch 0](plans/2026-12-05-kế-hoạch-0-dọn-nền.md) (đã duyệt); [Kế hoạch 1](plans/2026-12-06-kế-hoạch-1-trạm-và-bộ-dựng.md) (xong); [Kế hoạch 2](plans/2026-12-08-kế-hoạch-2-web-app-và-mvp.md) (đã duyệt) |
| Cập nhật lần cuối | 13/12/2026 |

## Bản đồ giai đoạn

| Giai đoạn | Tên | Khi xong, người dùng làm được gì | Kế hoạch | Cần xong trước | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 0 | Dọn nền và chuẩn hóa tiếng Việt (tuần 1–2) | Gọi API là ra video tiếng Việt đọc đúng số và ký hiệu, phụ đề không tách từ ghép, chạy bằng Docker | [Kế hoạch 0](plans/2026-12-05-kế-hoạch-0-dọn-nền.md) | — | 🔄 |
| 1 | Kiến trúc trạm và bộ dựng FFmpeg (tuần 3–6) | Công thức "Video bán hàng từ clip thật" (M1–M6) chạy từ đầu đến cuối bằng bộ dựng FFmpeg, ra 3–5 phiên bản hook | [Kế hoạch 1](plans/2026-12-06-kế-hoạch-1-trạm-và-bộ-dựng.md) | 0 | ✅ |
| 2 | Web app và MVP thương mại (tuần 7–10) | Shop tự đăng ký, nạp tiền VietQR, tạo và tải video; credit tính đúng; dữ liệu các shop cô lập | [Kế hoạch 2](plans/2026-12-08-kế-hoạch-2-web-app-và-mvp.md) | 1 | 🔄 |
| 3 | Mở rộng công năng AI (tháng 4–6) | Đủ 6 công thức chạy ổn trên production, GPU tự bật tắt, trang quản trị có chi phí theo job | [Kế hoạch 3](plans/2026-12-10-kế-hoạch-3-đủ-6-công-thức.md) | 2 | 🔄 |

Ký hiệu: ⬜ chưa làm, 🔄 đang làm, ✅ xong (có bằng chứng).

---

## Giai đoạn 0: Dọn nền và chuẩn hóa tiếng Việt

Chi tiết từng thẻ (làm gì, phụ thuộc, "Nhìn thấy ở", ngoài phạm vi) nằm trong [Kế hoạch 0](plans/2026-12-05-kế-hoạch-0-dọn-nền.md), mục 4. Bảng dưới chỉ để theo dõi trạng thái.

| Thẻ | Tên | Xong khi (rút gọn) | PR | Trạng thái |
| :--- | :--- | :--- | :--- | :--- |
| T0.1 | Repo riêng, cắt CI, test baseline | Có remote `origin` (repo riêng) và `upstream`; CI chỉ còn job cần thiết; số test baseline ghi ở mục "Nhật ký" | [#1](https://github.com/dangpham-work/xuong-video-ai/pull/1) | ✅ |
| T0.2 | Walking skeleton: video tiếng Việt qua API | `smoke_api.py` in "ĐẠT": 1080×1920, có âm thanh, có phụ đề | [#2](https://github.com/dangpham-work/xuong-video-ai/pull/2) | ✅ |
| T0.3 | Đổi tên, dọn link quảng cáo | README và `webui/` không còn tên miền tài trợ; test bằng baseline | [#3](https://github.com/dangpham-work/xuong-video-ai/pull/3) | ✅ |
| T0.4 | Bản đồ mã nguồn (Đăng tự lần luồng) | Mỗi hàm trong luồng có `file:dòng` đối chiếu với log job thật | | ⬜ |
| T0.5 | Chuẩn hóa tiếng Việt cho giọng đọc | Test xanh; chữ gửi TTS đã chuẩn hóa, phụ đề giữ chữ gốc; Đăng nghe xác nhận | [#4](https://github.com/dangpham-work/xuong-video-ai/pull/4) | ✅ |
| T0.6 | Ngắt dòng phụ đề không tách từ ghép | Không tách từ ghép, mỗi dòng ≤ 26 ký tự, chữ dạng NFC | [#5](https://github.com/dangpham-work/xuong-video-ai/pull/5) | ✅ |
| T0.7 | Giọng VieNeu-TTS v3 Turbo | Test giả lập xanh; smoke ra video với giọng Bắc và Nam | [#6](https://github.com/dangpham-work/xuong-video-ai/pull/6) | ✅ |
| T0.8 | Giọng FPT.AI và chuỗi dự phòng | Test giả lập cho ba nhánh dự phòng; gọi thật nếu có key | [#7](https://github.com/dangpham-work/xuong-video-ai/pull/7) | ✅ |
| T0.9 | Docker Compose, nghiệm thu giai đoạn | `docker compose up -d` rồi smoke đạt mọi điều kiện của Kế hoạch 0, mục 5 | [#8](https://github.com/dangpham-work/xuong-video-ai/pull/8) | ✅ |

## Giai đoạn 1 đến 3 (thẻ ở mức luồng, chi tiết hóa khi mở giai đoạn)

### Giai đoạn 1: Kiến trúc trạm và bộ dựng FFmpeg
- Tách `_run_pipeline` thành các trạm độc lập và bộ chạy công thức YAML.
- Chốt hợp đồng Timeline JSON (JSON Schema) và bộ dựng FFmpeg cắm vào `RenderBackend`, chuyển bằng công tắc cấu hình; hỗ trợ `h264_nvenc`.
- Trạm cốt lõi: `ingest` (file và `yt-dlp`), `silence_cut`, `scenes`, `transcribe`, `script` (LLM nhiều nhà cung cấp), phụ đề karaoke.
- 5 mẫu dựng bán hàng và cơ chế sinh nhiều phiên bản hook.

### Giai đoạn 2: Web app và MVP thương mại
- Web app: đăng nhập, workspace, chọn công thức, form sinh từ YAML, tiến độ từng trạm theo thời gian thực, xem và tải video.
- M7 bộ lọc từ khóa, M8 nhãn AI và báo cáo xuất file.
- M12 phân quyền shop và agency, ví credit, VietQR.
- Gỡ MoviePy khi bộ dựng FFmpeg ổn định. Mở thử cho 10–20 shop.

### Giai đoạn 3: Mở rộng công năng AI
- M9 cắt livestream, M10 bản địa hóa (theo giới hạn ở [bối-cảnh.md](bối-cảnh.md)), M11 ảnh thành video và avatar.
- Worker GPU tự bật tắt; trang quản trị có chi phí API và GPU theo job.

## Bảng tiến độ theo luồng

| Luồng | Test | Chạy trên máy | Docker | Nghiệm thu |
| :--- | :--- | :--- | :--- | :--- |
| Gọi API → video tiếng Việt đọc đúng số (GĐ0) | ⬜ | ⬜ | ⬜ | ⬜ |
| Công thức bán hàng từ clip, bộ dựng FFmpeg (GĐ1) | ✅ | ✅ | ✅ | ✅ (13/13) |
| Shop đăng ký → nạp VietQR → tạo và tải video (GĐ2) | ✅ | ✅ | ✅ (clone sạch, Playwright 12/12) | ⬜ (chờ deploy, chuyển khoản thật, mở thử) |
| Đủ 6 công thức trên production (GĐ3) | ✅ | 🔄 (chạy thật 5/5 công thức mới bằng bản dự phòng CPU) | ⬜ | ⬜ |

## Việc phát sinh

- **12/12/2026 (Kế hoạch 6):** công thức `ban_hang_tu_clip` bắt buộc ô file `clips` kể cả khi có `video_links`. Vì vậy dán link ở trang Tổng quan vẫn phải thêm clip, và MCP chỉ tạo được job bằng công thức nhận link (vd. `cat_livestream`). Muốn cho phép chỉ dùng link thì cần đổi luật kiểm ô nhập (bắt buộc một trong hai ô), việc này Đăng quyết.
- **12/12/2026:** `resource/fonts/UTM Kabel KT.ttf` của repo gốc chưa rõ giấy phép dùng thương mại; T6.9 không cho chọn phông này.
- Repo gốc có code tích hợp riêng cho nhiều dịch vụ tài trợ (`aigei`, `loomloom`, `ofox`, `useapi`, `infistar`, `jalapeno`…). Giai đoạn 0 chỉ dọn link trong README và giao diện; quyết định giữ, ẩn hay xóa phần code ở Giai đoạn 2.
- **Edge TTS hỏng với giọng tiếng Việt (05/12/2026, từ khoảng 10 giờ):** câu tiếng Việt ≥ khoảng 30 ký tự trả `NoAudioReceived` (cả HoaiMy và NamMinh, có hay không có dấu câu); câu rất ngắn và câu tiếng Anh vẫn đọc được. Lỗi phía dịch vụ, không do chuẩn hóa. Vì vậy kết luận "Edge từ chối số điện thoại viết thành chữ" ở T0.5 có thể sai nguyên nhân; quy tắc giữ nguyên chữ số điện thoại vẫn an toàn, nhưng nên thử lại khi Edge ổn. Chuỗi dự phòng đỡ được; VieNeu nên là giọng mặc định (chờ Đăng chốt).
- Chế độ phụ đề từng từ (`word_by_word`) vẫn hiện chữ đọc ("một trăm chín mươi chín nghìn") vì không có ghép theo câu.
- Tách từ dùng từ điển YAML; muốn dùng `pyvi` (MIT, kéo theo scikit-learn) thì Đăng duyệt cài gói.
- Tham số theo dõi còn ngoài phạm vi T0.3: `docs/skill/mpt_agent.py` (useapi, Kimi, VolcEngine), chú thích trong `config.example.toml` (Kimi, Runcrate), `docs/release-notes-v1.3.11.md`.
- API: request không ghi `voice_name` vẫn dùng mặc định `zh-CN-XiaoxiaoNeural-Female` của repo gốc (hằng số trong `app/models/schema.py`, có test gốc khẳng định). GĐ1 quyết có đổi sang VieNeu không. README phần Docker (việc của Codex) làm sau khi merge xong chuỗi PR, tránh xung đột README.
- Cách lấy bản vá từ `upstream` mà ít xung đột: thử lần đầu sau Giai đoạn 0, ghi lại các bước vào [quy-trình.md](quy-trình.md) mục 4.

- **GĐ1, `aselect` của FFmpeg 8.0.1** không bỏ khung nào (đã thử `aselect=0`); `silence_cut` cắt tiếng bằng `atrim`. Kiểm lại khi đổi bản FFmpeg trong Docker.
- **GĐ1, tốc độ đọc:** HoaiMy đọc khoảng 12,5 ký tự/giây, chậm hơn mức 15 ký tự/giây trạm `script` giả định, nên video 30 giây ra 36–37 giây. **Đã đo VieNeu (08/12/2026):** Trúc Ly 20,7, Thùy Dung 21,0 ký tự/giây, nhanh hơn mức giả định. Một hằng số chung không hợp cả Edge lẫn VieNeu: nên đưa `CHARS_PER_SECOND` (đang viết cứng ở `stations/script.py` và `stations/tts.py`) vào YAML theo giọng.
- **GĐ3, ảnh Docker GPU:** `ctranslate2 4.7.1` (faster-whisper) cần cuBLAS 12; pod RunPod Ubuntu 24.04 chỉ có cuBLAS 13 nên phải cài thêm `nvidia-cublas-cu12` và đặt `LD_LIBRARY_PATH`. Ghi vào ảnh worker GPU khi làm GĐ3.
- **GĐ1, mẫu kịch bản:** tên sản phẩm dài bị rút còn 24 ký tự ở ranh giới từ nên hook có thể cụt ("…áo thun cotton nam form"). Nên cho người dùng nhập tên ngắn hoặc chọn hook không chèn tên.
- **GĐ1, báo cáo:** trạm `export` tự ghi trạng thái của mình là "đang chạy" trong `bao_cao.md`.

- **GĐ1, nhãn AI:** công thức `ban_hang_tu_clip` để `ai_label` mặc định tắt, trạm `plan_sales` mặc định bật. Đăng chốt theo luật sàn (TikTok, Shopee) rồi sửa một chỗ.
- **GĐ1, soát cuối (Minor, để sau):** nhạc nền tắt trong 0,5 s cuối mỗi video; upload bị ghi hết ra đĩa tạm trước khi kiểm dung lượng; file mp4 dở dang nằm lại ở `output/` khi dựng lỗi; vài chữ và thông số mẫu (nhãn AI, "TRƯỚC / SAU", `cta.min_seconds`) còn viết cứng; `silence_cut` chưa bắt lỗi quá giờ. Chi tiết ở ledger của Kế hoạch 1.

- **CI sát trần thời gian (07/12/2026):** job `Python 3.11 tests` chạy 25–28 phút, `timeout-minutes: 30` trong `.github/workflows/ci.yml`; lần chạy của #25 commit `d2f7ca4` bị hủy ở 30 phút 19 giây dù mọi test đạt. Lặp lại lần hai ở #26 (`87041ae`, hủy ở 30 phút 3 giây, bước cuối). Đã nâng lên 45 phút trong #26 (commit riêng, Đăng có thể bỏ); tách job xvai riêng để sau.

- **GĐ3, việc còn lại:** máy chủ GPU đã viết (`gpu_server/`, T3.9) nhưng chưa chạy trên GPU thật; quyền thương mại của trọng số MuseTalk chưa rõ (HDTF); chạy thật bước dịch của `ban_dia_hoa_video` với LLM; Whisper `small` nghe sai vài từ tiếng Việt nên phụ đề cần `large-v3`; 5 giá mới trong `bang_gia.yaml` chờ Đăng chốt; nhân bản giọng chưa làm.
- **T4.5 (13/12/2026):** model của khóa khách để trống trong `config/xvai/khoa_ai.yaml`, nghĩa là dùng model mặc định của repo gốc (Gemini đang là `gemini-3.1-pro-preview`, đắt với khách). Đăng chọn model rẻ hơn (vd. bản flash) rồi điền một dòng. Job đã tạo giữ dấu "dùng khóa shop" dù shop đổi gói sau đó.
- **T4.8 (13/12/2026):** `compose.yaml` đặt `container_name` cố định (`xvai-redis`, `xvai-postgres`…), nên không chạy được hai stack trên cùng máy; diễn tập phải thêm override `container_name: !reset null`. Helper Playwright gọi `docker compose exec` cần `COMPOSE_PROJECT_NAME` khi đổi tên project.
- **T4.6 (13/12/2026):** "Để sau" ở thẻ nhắc thiết lập chỉ lưu trên trình duyệt (localStorage), đổi máy thì thẻ hiện lại.
- **T4.2, chống lạm dụng thư:** chưa giới hạn số lần đăng ký theo IP. Cần làm ở Caddy hoặc thêm CAPTCHA trước khi quảng cáo rộng.
- **T4.7:** hình video ở trang giới thiệu là hình vẽ minh họa; thay bằng ảnh chụp video thật khi Đăng có video mẫu được phép dùng.
- **Thanh menu (có từ trước T4.3):** `Shell.tsx:89` đặt `<details key={path}>`, trùng key với link "Tổng quan" khi đang ở trang chủ workspace; React cảnh báo trong console. Sửa nhỏ, làm cùng T4.6 (thanh menu mới).
- **T4.4:** API đối tác (`/api/open/v1`) cũng nhận `product_id` vì dùng chung `job_service.create`, nhưng trang Tài liệu API chưa ghi. Thêm vào tài liệu nếu Đăng muốn mở cho đối tác.
- **T4.3:** logo và màu shop mới áp cho công thức dùng `plan_sales` (`ban_hang_tu_clip`, `anh_thanh_video`); các công thức khác chưa có.
- **Nhạc nền của repo gốc** lấy từ YouTube (README cũ), không dùng cho khách trả tiền; production đọc `XVAI_MUSIC_DIR`.

## Nhật ký

- **05/12/2026:** Clone MoneyPrinterTurbo v1.3.11 vào `~/VSCODE/xvai`. Khảo sát luồng xử lý (xem Kế hoạch 0, mục 2). Kiểm giấy phép 22 model và thư viện ([bối-cảnh.md](bối-cảnh.md)). Viết Kế hoạch 0 bản nháp và bộ tài liệu cho AI: `AGENTS.md`, `CLAUDE.md`, `docs/xvai/`, `.agents/rules/kiem-thu.md`, mẫu PR.
- **05/12/2026, T0.1:** Đăng đồng ý cả 13 đề xuất. Test baseline trên máy, mã repo gốc chưa sửa (commit `0be6677`), Python 3.11.18, không chạy Redis nên test cần Redis bị bỏ qua: **3.891 đạt, 88 bỏ qua, 0 lỗi**, 13.143 subtest đạt, 9 phút 36 giây, tốn tối đa khoảng 1,1 GB RAM. Lệnh: `uv run --no-sync python -X utf8 -m pytest -q test`.
- **05/12/2026, T0.1:** Tạo repo riêng tư `dangpham-work/xuong-video-ai`, remote `origin`; `upstream` giữ repo gốc. Bật bảo vệ nhánh `main`. Cắt CI (chỉ Python 3.11, bỏ job Windows, bỏ lịch `security.yml`, `docker-ghcr.yml` chỉ chạy tay). Sửa `.gitignore` để `test/xvai/**/test_*.py` lên được Git (repo gốc chặn mọi `test_*.py` ngoài `test/` và `test/services/`).
- **05/12/2026, T0.2:** `scripts/xvai/smoke_api.py` in "ĐẠT" trên máy (API chạy bằng `uv run python main.py`, giọng Edge `vi-VN-HoaiMyNeural-Female`, 3 clip mẫu sinh bằng `scripts/xvai/make_samples.py`): video 1080×1920 h264 30 fps, có luồng AAC, phụ đề 6 câu, video 14,42 giây và giọng 14,424 giây. **Test đỏ cho T0.5:** chép lại audio bằng Whisper small thì nghe "199k" thành "199 ca", "sp" thành "ép pê", "24/7" thành "24-7"; phụ đề vẫn giữ "199k", "sp", "50%", "24/7". Whisper đổi số về chữ số nên Đăng cần nghe để chắc.
- **05/12/2026, T0.5:** module `app/xvai/vi_text` và điểm nối trong `task.py` (2 chỗ). Smoke job `e73f20c5…`: `tts_text.txt` có "một trăm chín mươi chín nghìn", "hai sản phẩm", "năm mươi phần trăm", "hai tư trên bảy"; `subtitle.srt` giữ "199k", "sp", "50%", "24/7". Whisper chép lại: "199.000", "sản phẩm", "24 trên 7" (trước là "199 ca", "FP", "24-7"). Bộ test đầy đủ: 3.968 đạt, 89 bỏ qua, 0 lỗi. Chờ Đăng điền `test/xvai/data/bang_ca_doc_so.yaml` và nghe video.
- **05/12/2026, T0.5 (sau soát):** trợ lý soát độc lập (Opus) tìm 12 lỗi, sửa 11 kèm test tái hiện. Smoke với hotline: Edge từ chối số điện thoại viết thành chữ (3/3 lần) nên giữ nguyên chữ số; thêm dự phòng đọc lại bằng chữ gốc.
- **05/12/2026, T0.6:** ngắt dòng bằng từ điển từ ghép `config/xvai/tu_ghep.yaml` (thử `pyvi` bị chặn vì phải cài gói, chờ Đăng quyết). Phát hiện font mặc định `STHeitiMedium.ttc` thiếu 33/67 chữ có dấu (ô vuông ở chữ "xả"); giọng tiếng Việt tự đổi sang `BeVietnamPro-Bold.ttf`. Bộ test đầy đủ: 4.016 đạt, 89 bỏ qua, 0 lỗi.
- **05/12/2026, Edge TTS:** sau vài chục lần gọi thử, Edge từ chối cả câu thường (chỉ đọc câu rất ngắn), có thể bị giới hạn tần suất. Smoke kịch bản khó chờ thử lại.
- **05/12/2026, T0.6 (sửa):** smoke VieNeu lộ dòng cuối trơ một chữ ("1,5tr", "sp"); hàm chi phí giờ tính mọi dòng nên các dòng dài đều (commit `031144e`).
- **05/12/2026, T0.7:** `app/xvai/vieneu_tts.py` đọc từng câu qua server VieNeu (pcm 48 kHz, mốc thật từng câu). Server: commit `517cf6f`, 25 giọng. Smoke kịch bản khó ĐẠT với `vieneu:Trúc Ly` (Bắc, job `dba1b52d…`) và `vieneu:Thùy Dung` (Nam, job `ef682b12…`); log xác nhận VieNeu đọc, không chuyển dự phòng.
- **05/12/2026, T0.8:** `app/xvai/fptai_tts.py` theo tài liệu FPT.AI v5; chuỗi dự phòng `app.xvai_tts_fallback`. Chưa gọi FPT.AI thật (chưa có khóa). Job thật `6731bf03…` với `fptai:banmai` không khóa: log ghi chuyển sang Edge, Edge từ chối, chuyển sang không giọng, video vẫn ĐẠT.
- **05/12/2026, T0.9:** `compose.yaml` (api, webui, redis, profile `vieneu` build từ GitHub ghim commit). Từ bản clone sạch (không `config.toml`, `storage`, `.venv`): `docker compose --profile vieneu up -d --build` thành công, 4 dịch vụ chạy, VieNeu `healthy`, API tự chép `config.toml`. Smoke qua API trong Docker với `vieneu:Trúc Ly` ĐẠT (job `ad41824c…`, 1080×1920, có âm thanh, 4 mốc phụ đề chữ gốc); job nằm trong Redis (`dbsize` = 1).
- **05/12/2026, T0.3:** Codex làm qua `codex exec` (lần 1 dừng đúng luật vì file ngoài phạm vi; lần 2 sửa xong nhưng không chạy được test). Claude soát: siết 2 assert bị lỏng, trả 1 test sửa sai phạm vi về nguyên bản. Bộ test đầy đủ: 3.896 đạt, 88 bỏ qua, 0 lỗi.
- **05/12/2026, merge:** Đăng duyệt merge #2 (`005f6a1`) và #3 (`cfbeb91`); #4–#8 chờ Antigravity kiểm. Đăng chốt VieNeu làm giọng mặc định: `[ui] tts_server = "vieneu"`, `voice_name = "vieneu:Trúc Ly"` (WebUI, CLI) và mặc định của `smoke_api.py`; chuỗi dự phòng giữ Edge rồi không giọng. Codex làm thêm: 30 câu và 20 từ ghép (T0.6), danh sách giọng VieNeu trong WebUI và README (T0.7).
- **05/12/2026, kiểm thử:** Antigravity (chạy bằng `agy -p`, quyền lệnh cấp hẹp trong phiên) kiểm PR #4–#8 trên nhánh đỉnh: đạt mọi dòng tự kiểm được; tìm ra lỗi giọng trả phí bị gọi lại và mất `tts_text.txt` (đã sửa ở T0.8 kèm test). Đăng duyệt merge lần lượt: #4 `f4fbe69`, #5 `7442372`, #6 `6c8bcb8`, #7 `fc8a683`.
- **05/12/2026, T0.9:** #8 merge (`74c2dca`), kèm mục README "Chạy bằng Docker" (Codex). CI `main` xanh. Giai đoạn 0 còn: T0.4, Đăng nghe xác nhận cách đọc số (tiêu chí 3), điền `test/xvai/data/bang_ca_doc_so.yaml`.
- **05/12/2026, T0.5 (Đăng xác nhận):** Đăng nghe 2 video VieNeu (Trúc Ly, Thùy Dung): đọc số, tiền, %, viết tắt đúng (tiêu chí 3 đạt). Đăng chốt cả 15 đề xuất trong `test/xvai/data/bang_ca_doc_so.yaml`; test bảng ca chạy thật: `test/xvai` 206 đạt, 0 bỏ qua. Giai đoạn 0 còn T0.4 (khung ở nhánh `feat/t0-4-ban-do`, Đăng tự lần luồng).
- **06/12/2026, Kế hoạch 1:** Claude (Opus 5.5) viết bản nháp Kế hoạch Giai đoạn 1: 12 thẻ (T1.1–T1.12), 3 hợp đồng (`job_context`, trạm, Timeline JSON v1), 9 chỗ trống Đăng điền. Chờ Gemini phản biện và Đăng duyệt trước khi code.
- **06/12/2026, GĐ1 (T1.1–T1.12):** code theo Kế hoạch 1 trên 12 nhánh nối tiếp, PR nháp #12–#23. Bộ dựng FFmpeg dựng theo bước (một lệnh duy nhất ngốn 3,9 GB rồi bị dừng; theo bước 0,94 GB): video 30 s 1080×1920, 10 clip dựng trong 30 s (35,9 s khi giới hạn 4 nhân), dựng lại cùng md5. Chạy thật `run_recipe.py ban_hang_tu_clip` (3 clip + 1 ảnh, 3 phiên bản, giọng Edge HoaiMy vì VieNeu tắt): 3 video 1080×1920 36–37 s, mẫu kịch bản, dựng 31–35 s mỗi bản; dựng lại `timeline_v1.json` hai lần (4 nhân) cùng md5, 45 s. `silence_cut` với video nói 5 phút: rút 15,23%. Bộ test đầy đủ: **4.436 đạt, 88 bỏ qua, 0 lỗi** (10 phút 57 giây); ruff sạch. Chưa làm: Docker (12.3), LLM thật, `h264_nvenc` thật, link TikTok/YouTube thật, Đăng nghe video.
- **06/12/2026, GĐ1 soát cuối:** reviewer Opus soát cả nhánh, tìm 1 Critical, 6 Important, 5 Minor. Đã sửa đủ 7 lỗi nặng, mỗi lỗi có test thấy đỏ trước: API đọc được file bất kỳ trên máy chủ qua `inputs.clips`; clip dài hơn nguồn làm bộ dựng chết; LLM lỗi mạng bị gọi lại lần hai; kịch bản dạng chuỗi bị tách ký tự; hai bộ chạy cùng một job; SSRF qua extractor `generic` của yt-dlp; luồng cũ chết với đoạn nguồn ngắn. Sau khi sửa, bộ test đầy đủ: **4.459 đạt, 88 bỏ qua, 0 lỗi** (11 phút); chạy lại `run_recipe.py` (mẫu `flash_sale`, 2 phiên bản) ra 2 video trong 149 giây (trước 466 giây, nhờ bỏ thử lại giọng đã lỗi).
- **06/12/2026, GĐ1 dựng tất định trên CI:** test dựng 3 lần cùng md5 đỏ ngẫu nhiên chỉ trên CI (#14, #16, #19, #21). Chẩn đoán bằng md5 từng file trung gian: (1) khung cuối mỗi clip lệch khi nguồn mở vừa khít → mở nguồn dư 1 s (`INPUT_SLACK`); (2) mọi file trung gian giống hệt, chỉ lệnh mã hóa cuối lệch → x264 chia luồng theo lát (`sliced-threads=1`, chậm hơn ~8%). Sau sửa: CI 6/6 lần xanh; dựng `timeline_v1.json` 3 lần trên 4 nhân cùng md5, 47,5 s (trước 44,9 s). Bản sửa đã đưa xuống nhánh T1.3 và merge lên chuỗi T1.4 → T1.12.
- **06/12/2026, GĐ1 bước 12.3 (Docker):** `docker compose --profile vieneu up -d` (dùng lại image và model sẵn có), `api` giới hạn `cpus: 4`. `smoke_api.py --recipe ban_hang_tu_clip --variants 3` ĐẠT cả 3 bản (job `896a54de…`, giọng `vieneu:Trúc Ly` thật, 3 hook khác nhau, video 24,8–27,0 s, 1080×1920, có tiếng và phụ đề); cả job 3 phút 45 giây, dựng 52–57 s mỗi bản trên 4 nhân (mục tiêu < 120 s). Dựng lại `timeline_v1.json` hai lần bằng CLI trong container: cùng md5 và trùng `v1.mp4` của job (`c2e839d5…`, FFmpeg 7.1.5). Tiêu chí 10: dựng 5 mẫu qua API, xem 16 khung (3 mốc mỗi mẫu và cảnh chia đôi trước/sau): đủ dấu, không ô vuông, không tràn lề. Sửa thêm: `job.json` tạo bằng `mkstemp` có quyền 0600, nay theo umask.
- **06/12/2026, sửa chuỗi PR:** #13–#23 đã squash-merge vào nhánh cha theo thứ tự từ dưới lên, nên code không về được `main` (#12 vẫn mở, base `docs/ke-hoach-1` đã merge). Gộp: nhánh `feat/t1-gop-giai-doan-1` = `feat/t1-12-cong-thuc-nghiem-thu` + merge `main` (xung đột duy nhất ở file này), mở một PR vào `main`, đóng #12. Bài học: PR nối tiếp phải merge từ trên xuống (#12 vào `main` trước), hoặc gộp một PR.
- **07/12/2026, kiểm lại tiêu chí 3 trên nhánh gộp:** API chạy trên máy, giọng Edge `vi-VN-HoaiMyNeural-Female`, `smoke_api.py` luồng cũ ĐẠT với cả hai bộ dựng: `moviepy` (job `f55207ee…`, 14,17 s) và `ffmpeg` (job `a06a5343…`, 14,23 s); cả hai 1080×1920, H.264 + AAC; log ghi đúng `render backend: …`. CI của PR #24 xanh, merge được. Tiêu chí còn mở chỉ chờ Đăng: merge #24, mục 6 Kế hoạch 1 (gói, GPU thuê, LLM trả phí), nghe video (tiêu chí 9), thử link thật (tiêu chí 7, cần `yt-dlp`).
- **07/12/2026, Đăng chốt mục 6 Kế hoạch 1:** merge #24 sau khi Gemini soát; thêm `yt-dlp`, `scenedetect`, `opencv-python-headless`, `json-repair` (bỏ `opencv-python` bản đầy đủ bằng override, vì bản này cần `libGL` và đè lên `cv2` của bản headless); Đăng tự thuê GPU thử `h264_nvenc` theo [hướng dẫn](hướng-dẫn-thử-nvenc-gpu-thuê.md); Đăng đã nghe video job `896a54de…`, giọng khớp phụ đề (tiêu chí 9 đạt). Nhánh `feat/t1-13-goi-phu-thuoc`: test gói thấy đỏ 4/4 rồi xanh; bộ test đầy đủ **4.467 đạt, 88 bỏ qua, 0 lỗi** (12 phút 39 giây); ruff sạch; `uv pip compile` theo cách Docker cài không kéo `opencv-python`. Lệnh dựng trong hướng dẫn chạy thử trên máy không GPU: lùi về `libx264` đúng như mô tả, 37,7 s, RAM tối đa 0,85 GB. Còn mở: tiêu chí 4 (chạy nvenc thật), tiêu chí 7 (thử 1 link TikTok/YouTube của Đăng), Gemini soát và merge #24.
- **07/12/2026, tiêu chí 7 (M1, link thật):** trạm `ingest` với link YouTube của Đăng (`Jac87-DFZ4Q`), `yt-dlp==2026.12.6`: tải và chuẩn hóa thành `norm_00.mp4` H.264 + AAC, 1920×1080, 30 fps, 559 s, không dùng dự phòng, cả trạm 163 giây. Gemini đã soát #24, #25; Đăng cho merge.
- **08/12/2026, merge:** Đăng merge #24 (`0a6e581`); #25 vào nhánh gộp sau #24 nên không về `main`, đưa lên bằng #26 (`50adc4b`, cherry-pick, Đăng duyệt). CI #26 xanh sau khi nâng timeout (job chạy 30 phút 9 giây). Bài học thêm: trước khi merge vào nhánh cha, kiểm PR của nhánh cha còn mở.

- **08/12/2026, tiêu chí 4 (GPU thuê RunPod):** RTX 2000 Ada 16 GB, Ubuntu 24.04, FFmpeg 6.1.1 của Ubuntu có `h264_nvenc`; phép thử `pick_encoder` đạt ngay, không phải đặt `NVIDIA_DRIVER_CAPABILITIES`. Job mẫu `f9d5e0a6…` (4 file đầu vào khớp md5 với `test/resources/xvai/`), dựng lại `timeline_v1.json`:

  | | `libx264` | `h264_nvenc` |
  | :--- | :--- | :--- |
  | Loại GPU | RTX 2000 Ada (CPU 128 nhân) | RTX 2000 Ada |
  | Thời gian dựng | 57,5 s | **27,6 s** (dòng log ghi `encoder h264_nvenc`, không lùi về) |
  | RAM tối đa | 0,72 GB | 0,83 GB |
  | `ffprobe` | h264 1080×1920 + aac, 29,4 s | h264 1080×1920 + aac, 29,4 s |
  | Dung lượng | 18,0 MB | 28,1 MB (nvenc nén kém hơn ở cùng thiết lập) |

  Video đã chép về `~/Videos/xvai-nvenc/`. **Tiêu chí 4 đạt; Giai đoạn 1 đủ 13/13.**
- **08/12/2026, trạm `transcribe` trên CUDA (cùng pod):** `choose_model` chọn `large-v3`/`cuda`/`float16` như YAML; cần thêm `nvidia-cublas-cu12` (xem Việc phát sinh). Chép `output/v1.mp4` (29,4 s giọng HoaiMy): `large-v3` GPU nạp 2,8 s, chép 4,2 s (RTF 0,14), đúng hơn rõ (“cotton mát”, “mồ hôi”, “quần jean” thành “quần dân”); `small` CPU int8 chép 6,1 s (RTF 0,21 trên CPU 128 nhân, máy thường sẽ chậm hơn), sai nhiều hơn (“có tuần mát”, “màu hồi”, “công bị nhanh”).
- **08/12/2026, VieNeu trên GPU (commit `517cf6f`, backend `pytorch`, cùng pod):** dùng 1,5 GB VRAM, sẵn sàng sau 25 s. Tốc độ đọc: Trúc Ly 20,7 ký tự/giây, Thùy Dung 21,0 ký tự/giây. Một luồng RTF 0,40; song song 4/8/16 luồng tạo được 8,8/15,0/26,4 giây âm thanh mỗi giây. Số liệu cho worker GPU ở GĐ3. Đo xong thì Stop pod bằng `runpodctl` (pod cũng có script tự Stop sau 20 phút GPU rảnh).
- **08/12/2026, Kế hoạch 2:** Đăng duyệt cả 10 đề xuất ở mục 6 (bỏ qua Gemini phản biện), cho merge #27 (GĐ1 ✅) và #28; phạm vi phiên: T2.1–T2.12, dừng trước chuyển khoản thật, deploy, mở thử.
- **09/12/2026, merge GĐ2:** Đăng chuyển repo sang public (CI không còn bị chặn vì billing). CI xanh cả 10 PR; merge lần lượt #29 T2.1, #30 T2.2, #31 T2.3, #32 T2.4, #33 T2.5, #37 T2.8, #38 T2.9, #39 T2.10, #40 T2.11, #41 T2.13 (trước đó #34 T2.6, #35 T2.7, #36 T2.12). Nghiệm thu T2.13 trên clone sạch bằng `docker compose`: Playwright 12/12, video 1080×1920 có tiếng, sổ credit 34/34 shop khớp. `test_aigei::test_shared_cache_settles_one_download_across_processes` của repo gốc chập chờn khi máy tải nặng (chạy riêng 10/10 đạt).
- **10/12/2026, Kế hoạch 3:** Đăng yêu cầu làm tới sản phẩm cuối, không theo thứ tự lộ trình, để kinh doanh. Thêm 5 công thức (dự phòng CPU cho mọi phần AI), dịch vụ AI cắm ngoài, lãi gộp theo job, tự bật/tắt pod, lớp production (Caddy, sao lưu, dọn file theo lịch), trang điều khoản và bảo mật. Sửa hai lỗi có từ GĐ2: lệnh dọn và hoàn credit chưa được đặt lịch; `uploads/` của khách không bao giờ bị xóa. Credit nay chỉ thu phần đã giao. Chạy thật với Whisper `small`: `edit_noi_chuyen` 29 giây mất 47 giây; `cat_livestream` 88 giây ra 3 clip mất 83 giây. Chạy thật với giọng VieNeu: `anh_thanh_video` 24 giây, `avatar_ban_hang` 24 giây (không nhép môi), `ban_dia_hoa_video` 49 giây (nguồn tiếng Việt nên không qua LLM). Video ở `~/Videos/xvai-gd3/`. `test/xvai`: 770 đạt, 6 bỏ qua; Playwright 12/12.
- **10/12/2026, diễn tập production trên máy Đăng** (bộ compose production, tên miền `localhost`, dữ liệu và khóa thử): đăng ký, nạp 50.000 đ qua webhook Sepay giả (sai khóa bị chặn 401, gửi lặp không cộng hai lần), tạo video `ban_hang_tu_clip` giọng VieNeu 14,4 giây 1080×1920 mất 33 giây, trừ 5 credit, tải về được; tài khoản khác không xem được video (404). Chưa kiểm: máy chủ và tên miền thật, chứng chỉ Let's Encrypt, Sepay thật, LLM thật, GPU.
- **10/12/2026, livestream 1 giờ và giọng riêng (T3.10, T3.11):** video thử 1 giờ (giọng máy đọc, ảnh tĩnh, câu lặp lại ngẫu nhiên) ra 8 clip không chồng nhau trong 25 phút trên CPU 20 luồng, Whisper `small`, RAM cao nhất 1,7 GB; trước khi sửa, bước chép lời lên 4,4 GB và bị `earlyoom` dừng. Tiêu chuẩn 10–15 phút của đề bài cần GPU, chưa đo. Giọng riêng: mẫu là giọng nam VieNeu, giọng ra 114 Hz so với mẫu 109 Hz; chưa thử với người thật. Sửa lỗi danh sách giọng chỉ hiện 1 trong 25 giọng.
- **12/12/2026, T4.3 hồ sơ shop ([#56](https://github.com/dangpham-work/xuong-video-ai/pull/56)):** logo, màu chính, câu kêu gọi, giọng và kiểu dựng mặc định; hồ sơ chép vào job lúc tạo. Timeline v1 thêm `brand` (không bắt buộc). Test: `test_shop_brand.py` 16, `test_shop_profile.py` 17 (có dựng thật và trích khung), `test/xvai/saas` 226/226, toàn bộ `test/xvai` 929 đạt, 6 bỏ qua; Playwright 21/21.
- **12/12/2026, T4.4 danh sách sản phẩm ([#57](https://github.com/dangpham-work/xuong-video-ai/pull/57)):** lưu tên, giá, điểm nổi bật, tối đa 5 ảnh (mã hóa lại bằng Pillow); form tạo video có ô "Sản phẩm đã lưu", chọn thì tự điền, vẫn sửa được; ảnh chép vào job nên xóa sản phẩm không hỏng video cũ. Test: `test_products.py` 30 (có cô lập shop A/B, tên ảnh `../`, ảnh giả), toàn bộ `test/xvai` 955 đạt, 6 bỏ qua; Playwright 22/22.
- **Rủi ro vận hành:** một worker chạy từng job một, livestream dài chiếm worker hàng chục phút và khách khác phải chờ. Có khách thật thì chạy ít nhất 2 worker.
