# Kế hoạch 3: Đủ 6 công thức, dịch vụ GPU cắm ngoài, chi phí theo job

Ngày 10/12/2026, Đăng giao bằng `/goal`: "hoàn thành sản phẩm cuối luôn, không cần theo lộ trình, và cho biết cần cung cấp và làm gì để tiếp tục". Vì vậy kế hoạch này mở Giai đoạn 3 khi Giai đoạn 2 còn chờ các bước của Đăng (deploy, chuyển khoản thật, mở thử). Không bỏ quyết định nào trong `bối-cảnh.md`.

## 1. Mục tiêu đợt này

Cả 6 công thức của đề bài chạy được từ đầu đến cuối trên máy không GPU, mỗi phần AI nặng có phương án dự phòng; khi Đăng có GPU hoặc khóa API thì chỉ cần điền URL dịch vụ là dùng được bản AI thật.

**Xong khi:**
1. `GET /api/xvai/recipes` trả đủ 6 công thức; web app sinh form cho cả 6 (form sinh từ YAML, không sửa giao diện).
2. Mỗi công thức có test chạy thật với FFmpeg (clip tổng hợp), ra MP4 1080×1920 có tiếng.
3. Mỗi trạm mới có test cho nhánh dự phòng, và test cho nhánh gọi dịch vụ (máy chủ giả trong test).
4. `bang_gia.yaml` có giá cho cả 6 công thức; ước tính credit chạy cho mọi công thức.
5. Chi phí API và GPU của từng job ghi vào `job.json`; trang quản trị đọc được tổng chi phí theo job.
6. Bộ bật/tắt pod GPU theo hàng đợi: có code, có test với API giả; chạy thật cần khóa RunPod của Đăng.
7. Bộ test `test/xvai` xanh, ruff sạch.

**Ngoài phạm vi (cần Đăng hoặc GPU):** chạy thật máy chủ GPU (mã ở `gpu_server/`, thẻ T3.9); nghiệm thu "livestream 1 giờ trong 10–15 phút" (cần GPU); nghe thử lồng tiếng.

## 2. Hợp đồng dịch vụ AI cắm ngoài

Mọi model nặng chạy ngoài tiến trình API, sau một hợp đồng HTTP chung (`app/xvai/ai_services.py`, cấu hình `config/xvai/dich_vu_ai.yaml`):

- `POST <url>` dạng multipart: `file` (bắt buộc), `file2` (tùy chọn), `params` (chuỗi JSON).
- Đầu đề `Authorization: Bearer $XVAI_AI_TOKEN` nếu biến môi trường có giá trị.
- Trả 200 kèm nội dung file kết quả, hoặc 202 `{"job": id}` rồi `GET <url>?job=<id>` tới khi xong (proxy của RunPod cắt kết nối quá 100 giây). Đầu đề tùy chọn: `X-Cost-USD`, `X-GPU-Seconds` để ghi chi phí.
- URL để trống (mặc định), hoặc gọi lỗi, thì trạm dùng phương án dự phòng và ghi chú vào báo cáo.
- URL đặt bằng YAML hoặc biến môi trường `XVAI_SVC_<TÊN>_URL` (ví dụ `XVAI_SVC_CUTOUT_URL`).

| Dịch vụ | Model gợi ý (giấy phép đã kiểm) | Dự phòng trên CPU |
| :--- | :--- | :--- |
| `cutout` | BiRefNet (MIT) | Giữ ảnh gốc, đặt trên phông studio dựng bằng FFmpeg |
| `motion` | Wan2.2 (Apache-2.0) hoặc fal.ai | Ken Burns (zoom chậm) trên ảnh |
| `lipsync` | MuseTalk (MIT), LatentSync 1.6 | Ảnh chân dung zoom chậm, giọng đọc đè lên |
| `separate` | Demucs (MIT) | Giữ tiếng gốc ở âm lượng nhỏ làm nền |
| `desub` | video-subtitle-remover chế độ STTN/LAMA (Apache-2.0, cần kiểm giấy phép từng model) | Không xóa, ghi chú vào báo cáo |

## 3. Các thẻ

| Thẻ | Việc | File chính | Kiểm bằng |
| :--- | :--- | :--- | :--- |
| T3.1 | Nền dùng chung: client dịch vụ AI, sổ chi phí, trạm `reframe` (dò mặt bằng OpenCV, đã có sẵn), phụ đề từ lời chép, mở rộng `MEDIA_STATIONS` / `PLAN_STATIONS`, `transcribe` nhận `language` | `app/xvai/ai_services.py`, `app/xvai/cost.py`, `stations/reframe.py`, `app/xvai/transcript_captions.py` | test đơn vị + máy chủ HTTP giả |
| T3.2 | `edit_noi_chuyen`: cắt lặng, bám mặt, zoom nhịp (punch-in), phụ đề lời gốc, thống kê giây đã cắt | `recipes/edit_noi_chuyen.yaml`, `stations/plan_talking.py` | test FFmpeg chạy cả công thức |
| T3.3 | `cat_livestream` (M9): chấm điểm cửa sổ theo từ khóa chốt đơn + độ to âm thanh (+ LLM chọn tiêu đề khi có), chọn 3–15 đoạn 15–60 s không chồng, mỗi đoạn một video có banner 3 s đầu | `stations/highlights.py`, `stations/plan_clips.py` | test chọn đoạn không chồng; test FFmpeg |
| T3.4 | `anh_thanh_video` (M11a): trạm `studio` (tách nền qua dịch vụ hoặc phông dựng sẵn), `motion` (dịch vụ hoặc Ken Burns), dùng lại script → tts → `plan_sales` | `stations/studio.py`, `stations/motion.py` | test FFmpeg |
| T3.5 | `avatar_ban_hang` (M11b): ô xác nhận đồng ý bắt buộc, trạm `lipsync` (dịch vụ hoặc ảnh động nhẹ), `plan_avatar` xen cảnh sản phẩm; nhãn AI luôn bật | `stations/lipsync.py`, `stations/plan_avatar.py` | test FFmpeg; test nhãn AI bắt buộc |
| T3.6 | `ban_dia_hoa_video` (M10, chỉ video có quyền dùng): ô xác nhận quyền bắt buộc, `translate` (LLM, giới hạn độ dài theo thời lượng câu gốc), `separate_audio`, `desub`, `dub` (đọc từng câu, tăng tốc tối đa 1,35x, câu vẫn dài thì đánh dấu), `plan_localize`. Không có remix chống trùng lặp, không xóa watermark | `stations/translate.py`, `stations/dub.py`, `stations/separate_audio.py`, `stations/desub.py`, `stations/plan_localize.py` | test với LLM giả; test FFmpeg |
| T3.7 | Chi phí và GPU: tổng chi phí trong `job.json`, API quản trị `/admin/costs`, bộ bật/tắt pod RunPod theo hàng đợi (chạy khô khi thiếu khóa) | `app/xvai/saas/routes_admin.py`, `app/xvai/gpu_autoscale.py`, `config/xvai/chi_phi.yaml` | test với API RunPod giả |
| T3.8 | Bảng giá cho 6 công thức, tên trạm trên web, cập nhật tài liệu | `config/xvai/bang_gia.yaml`, `web/src/lib/stations.ts`, `lộ-trình.md` | test bảng giá; `tsc` |
| T3.9 | Máy chủ GPU cho 5 dịch vụ, client gửi việc rồi hỏi kết quả | `gpu_server/`, `app/xvai/ai_services.py` | test HTTP thật với model giả; chạy thật trên pod cần Đăng thuê |
| T3.10 | Nhân bản giọng (M3) bằng VieNeu trên CPU: đoạn mẫu 3–8 giây phải có câu đồng ý (Whisper kiểm, không kiểm được thì từ chối), giọng chỉ dùng trong workspace của nó, luôn gắn nhãn AI | `voice_clone.py`, `saas/routes_voices.py`, migration 0003, `web/src/views/VoiceList.tsx` | `test_voices.py`, `voices.spec.ts`, chạy thật với VieNeu |
| T3.11 | Chép lời video dài theo khúc 10 phút, cắt ở chỗ im (trước đó livestream 1 giờ ngốn hơn 4 GB RAM và bị hệ thống dừng) | `stations/transcribe.py` | test cắt khúc, chạy thật video 1 giờ |

## 4. Rủi ro đã biết

- Máy phát triển không có model Whisper: `cat_livestream` và `edit_noi_chuyen` lùi về chọn đoạn theo độ to âm thanh và không có phụ đề lời gốc. Cần `models/whisper-small/` (CPU) hoặc GPU.
- `ban_dia_hoa_video` cần LLM để dịch; không có LLM thì job báo lỗi rõ ràng và hoàn credit.
- Bộ dò mặt Haar của OpenCV kém với mặt nghiêng; MediaPipe (Apache-2.0) tốt hơn nhưng phải cài gói, chờ Đăng duyệt.
