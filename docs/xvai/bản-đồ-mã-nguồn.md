# Bản đồ mã nguồn (T0.4)

> **Bản khung do Claude dựng ngày 05/12/2026.** Mục 1, 3, 4, 5 là phần tra cứu, Claude đã điền.
> **Mục 2 (luồng một video) là phần Đăng tự lần theo**: đặt breakpoint hoặc log, chạy
> `uv run python scripts/xvai/smoke_api.py`, rồi điền các ô `____`. Kế hoạch 0 ghi:
> "Đây là phần Đăng phải nắm chắc khi giải thích kiến trúc; AI chỉ soát lại."

## 1. Cây thư mục (phần cần biết)

| Thư mục / file | Làm gì |
|---|---|
| `main.py`, `app/asgi.py`, `app/router.py` | Khởi động FastAPI (cổng 8080), gắn các router |
| `app/controllers/v1/video.py` | API `/api/v1/videos`, `/tasks/{id}`, tải vật liệu; chọn hàng đợi Redis hay trong RAM |
| `app/models/schema.py` | `VideoParams` và các kiểu request; giọng mặc định của API (`DEFAULT_REQUEST_VOICE_NAME`) |
| `app/config/config.py` | Đọc `config.toml` (tự chép từ `config.example.toml` nếu thiếu), biến môi trường `MPT_APP_*` |
| `app/services/task.py` | Điều phối cả đường ống một video (`_run_pipeline`) |
| `app/services/voice.py` | Mọi nhà cung cấp giọng (Edge, Azure, Kokoro, …), tạo phụ đề từ mốc giọng |
| `app/services/subtitle.py` | Phụ đề bằng Whisper |
| `app/services/video.py` | Dựng video bằng MoviePy (GĐ1 thay bằng bộ dựng FFmpeg) |
| `app/services/render_backend.py` | Giao diện `RenderBackend` (chỗ cắm bộ dựng FFmpeg ở GĐ1) |
| `app/services/state.py` | Trạng thái job (Redis hoặc bộ nhớ) |
| `app/xvai/` | Code của Xưởng: `vi_text/` (đọc số), `tts_bridge.py`, `subtitle_wrap.py`, `vi_font.py`, `vieneu_tts.py`, `fptai_tts.py`, `smoke_checks.py` |
| `config/xvai/` | Từ điển YAML: `doc_chu.yaml` (đọc chữ), `tu_ghep.yaml` (từ ghép) |
| `webui/Main.py` | Streamlit nội bộ (khoảng 9.000 dòng) |
| `scripts/xvai/` | `smoke_api.py`, `make_samples.py` |
| `compose.yaml` | Docker của Xưởng: api, webui, redis, vieneu (profile) |

## 2. Luồng một video, Đăng tự lần (điền `____`)

Chạy smoke một lần, lấy `task_id`, rồi lần theo từ request tới file MP4.

| # | Bước | Hàm (`file:dòng`) | Đọc gì từ `params` / cấu hình | Ghi gì ra thư mục job |
|---|---|---|---|---|
| 1 | Nhận request `POST /api/v1/videos` | `____` | `____` | `____` |
| 2 | Đưa job vào hàng đợi | `____` | `____` | — |
| 3 | Bắt đầu đường ống | `____` | `____` | `____` |
| 4 | Kịch bản (bỏ qua khi đã có `video_script`) | `____` | `____` | `____` |
| 5 | Từ khóa tìm vật liệu | `____` | `____` | `____` |
| 6 | Giọng đọc (có điểm nối Xưởng: chuẩn hóa số, dự phòng) | `____` | `____` | `____` |
| 7 | Phụ đề (edge hay whisper; điểm nối: ghép chữ gốc, ngắt dòng) | `____` | `____` | `____` |
| 8 | Vật liệu video (local/pexels…) | `____` | `____` | `____` |
| 9 | Dựng video cuối | `____` | `____` | `____` |
| 10 | Cập nhật trạng thái, trả kết quả | `____` | `____` | `____` |

Sơ đồ luồng (Đăng tự vẽ, Mermaid hoặc ảnh):

```
____
```

## 3. Khóa cấu hình quan trọng

| Khóa | Mặc định | Tác dụng |
|---|---|---|
| `app.subtitle_provider` | `edge` | Phụ đề theo mốc giọng (`edge`) hay Whisper |
| `app.enable_redis` / `MPT_APP_ENABLE_REDIS` | `false` | Hàng đợi và trạng thái job trong Redis |
| `app.xvai_normalize_vi_tts` | `true` | Đọc số, tiền, % thành chữ trước khi gửi giọng Việt |
| `app.xvai_tts_fallback` | `["vi-VN-HoaiMyNeural-Female", "none"]` | Chuỗi giọng dự phòng (chỉ giọng Việt) |
| `app.xvai_vi_font_name` | `BeVietnamPro-Bold.ttf` | Font thay khi font đang chọn thiếu dấu |
| `[vieneu] base_url` / `XVAI_VIENEU_BASE_URL` | `http://127.0.0.1:8000` | Server VieNeu |
| `[fptai] api_key` / `FPTAI_API_KEY` | trống | Khóa FPT.AI (đặt trong `.env`) |
| `[ui] tts_server`, `voice_name` | `vieneu`, `vieneu:Trúc Ly` | Giọng ban đầu của WebUI và CLI |

## 4. Trạng thái và thư mục job

- Thư mục job: `storage/tasks/<task_id>/` (hàm `utils.task_dir`). Có: `script.json`, `audio.mp3`, `subtitle.srt`, `tts_text.txt` (chữ đã chuẩn hóa), `final-1.mp4`, …
- Trạng thái job: `app/services/state.py`, Redis khi bật, ngược lại trong bộ nhớ.
- Smoke tải kết quả về `storage/xvai-smoke/<task_id>/`.

## 5. Chỗ nối cho Giai đoạn 1

| Chỗ nối | Ở đâu | Ghi chú |
|---|---|---|
| `RenderBackend` | `app/services/render_backend.py` | Cắm bộ dựng FFmpeg đọc Timeline JSON |
| `_openai_compatible_tts` | `app/services/voice.py` | Gửi `mp3`, không dùng được cho VieNeu (chỉ nhận pcm/wav) |
| `subtitle_provider` | `task.generate_subtitle` | `edge` hay `whisper` |
| Điểm nối Xưởng trong `task.py` | `generate_audio`, `generate_subtitle`, `_run_pipeline` | Đọc số, dự phòng giọng, ngắt dòng, font |

## 6. Câu hỏi tự kiểm (Đăng trả lời sau khi lần luồng)

1. Request không ghi `voice_name` thì giọng nào được dùng, và quyết định ở dòng nào?
2. Vì sao phụ đề hiện "199k" trong khi giọng đọc "một trăm chín mươi chín nghìn"? Chỉ ra hai hàm làm việc đó.
3. Nếu VieNeu tắt giữa chừng, job đi qua những nhánh nào trước khi ra video?
4. Bật Redis thì trạng thái job nằm ở đâu, và API đọc lại nó thế nào?
5. Muốn thay MoviePy bằng FFmpeg ở GĐ1, cần sửa những file nào, và file nào không được đụng?
