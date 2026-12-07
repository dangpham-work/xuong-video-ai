# Kế hoạch Giai đoạn 1: kiến trúc trạm và bộ dựng FFmpeg

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Ngày viết: 06/12/2026. Trạng thái: **bản nháp, chờ Gemini phản biện và Đăng duyệt**.
Người viết: Claude Opus 5.5 · high. Bảng ở [phân-công.md](../phân-công.md) mục 9 ghi kế hoạch này viết bằng Fable 5.2; Đăng đặt lại mục tiêu khi phiên đang chạy Opus, nên Opus viết. Đăng muốn soát thêm bằng Fable thì mở phiên Fable, đọc file này và mục 6.

**Goal:** Công thức "Video bán hàng từ clip thật" (`ban_hang_tu_clip`, M1–M6) chạy từ đầu đến cuối bằng bộ dựng FFmpeg mới và ra 3–5 phiên bản hook. Bộ dựng MoviePy cũ vẫn chạy, chuyển qua lại bằng công tắc cấu hình.

**Architecture:** Code mới nằm trong `app/xvai/pipeline/` (hợp đồng: `JobContext`, `Station`, Timeline), `app/xvai/stations/` (mỗi trạm một file) và `app/xvai/render/` (bộ dựng). Bộ chạy công thức đọc `recipes/*.yaml`, gọi trạm theo thứ tự, mỗi trạm ghi vào `job_context` và cập nhật `job.json`. Trạm `plan_sales` xuất một Timeline cho mỗi phiên bản hook. Trạm `render` chỉ đọc Timeline, sinh `subtitles.ass` và một lệnh FFmpeg (danh sách tham số, không qua shell), rồi xuất MP4. Luồng API cũ của repo gốc dùng bộ dựng mới qua `FfmpegTimelineBackend`, cắm vào `RenderBackend` sẵn có.

**Tech Stack:** Python 3.11, pydantic v2 (đã có qua FastAPI), PyYAML, FFmpeg 8 (libass, `loudnorm`, `sidechaincompress`, `xfade`, `silencedetect`, `scdet`), faster-whisper 1.1.0 (đã có), litellm (đã có, qua `app/services/llm.py`). Gói mới chờ Đăng duyệt (mục 6): `yt-dlp`, `scenedetect`, `opencv-python-headless`, `json-repair`; tùy chọn: `mediapipe`, `auto-editor`.

**Spec:** [đề-bài.md](../đề-bài.md): kiến trúc (dòng 119–272), M1–M6 (dòng 277–319), yêu cầu tiếng Việt (dòng 361–380), phi chức năng (dòng 382–402), Giai đoạn 1 (dòng 416–421).

---

## 1. Bài toán (để Đăng kiểm mình hiểu đúng)

1. Giai đoạn 0 làm cho luồng cũ của MoneyPrinterTurbo nói tiếng Việt đúng. Giai đoạn 1 thay xương sống: luồng 2.200 dòng trong `task.py` thành **công thức YAML gọi các trạm**, và bộ dựng MoviePy thành **bộ dựng FFmpeg đọc Timeline JSON**.
2. Người dùng cuối của giai đoạn này vẫn là Đăng (qua CLI và API). Web app là việc của Giai đoạn 2, nhưng Giai đoạn 2 sẽ sinh form từ `inputs` của công thức và đọc tiến độ từng trạm trong `job.json`, nên hai hợp đồng này phải chốt ngay bây giờ.
3. Đầu vào: vài clip hoặc ảnh sản phẩm (có thể kèm link video), tên sản phẩm, giá, điểm nổi bật. Đầu ra: 3–5 MP4 9:16 1080×1920, mỗi bản một câu hook khác nhau, kèm `timeline.json`, `subtitles.ass`, `caption.txt`, `metadata.json`.
4. Không có LLM, không có GPU, không có `yt-dlp` hay `auto-editor`, công thức vẫn ra video (mọi trạm đều có phương án dự phòng).
5. Tiêu chí đo được: cùng một Timeline dựng hai lần ra file giống hệt (cùng md5); video 30 giây dựng dưới 2 phút trên CPU 4 nhân; giọng lệch phụ đề không quá 0,15 giây; video nói 5 phút có 20% im lặng được rút ngắn ít nhất 15%.

## 2. Khảo sát mã (06/12/2026, commit `95cf639`)

| Điều cần biết | Thực tế | Ảnh hưởng tới kế hoạch |
| :--- | :--- | :--- |
| Luồng điều phối | `_run_pipeline` ở `app/services/task.py:1732`: kiểm FFmpeg (1937) → `generate_script` (1947) → `save_script_data` (1984) → `generate_audio` (2005) → `generate_subtitle` (2051) → `get_video_materials` (2074) → `generate_final_videos` (2108–2115) | Không sửa luồng này. Luồng mới chạy song song, trong `app/xvai/pipeline/`; luồng cũ chỉ đổi bộ dựng qua công tắc (T1.4) |
| Chỗ nối bộ dựng | `RenderBackend` (Protocol, `app/services/render_backend.py:20`), `task.py:56` gắn cứng `LocalMoviePyBackend()`, gọi ở `task.py:1254` (`combine_videos`) và `task.py:1327` (`generate_video`) | Thêm `FfmpegTimelineBackend` và một hàm chọn backend theo cấu hình; sửa `task.py` đúng 1 dòng |
| Bộ mã hóa | Repo gốc đã có `video_codec` trong `config.toml` và hàm `_get_configured_video_codec` (`app/services/video.py:310`) có `h264_nvenc` và lùi về `libx264` | Bộ dựng mới đọc cùng khóa `video_codec`, không thêm khóa mới |
| LLM | `app/services/llm.py:362` `_generate_response(prompt)` đã hỗ trợ nhiều nhà cung cấp qua `llm_provider` (OpenAI, Gemini, DeepSeek, Ollama, Claude…) | Trạm `script` gọi lại hàm này, không viết client mới |
| Giọng đọc | `app/xvai/tts_bridge.py`: chuẩn hóa tiếng Việt, chuỗi dự phòng `xvai_tts_fallback`; `app/xvai/vieneu_tts.py` đọc từng câu | Trạm `tts` bọc `voice.tts` + `tts_bridge` theo từng câu, đo thời lượng thật từng file |
| Phụ đề | `app/xvai/subtitle_wrap.py`: `segment`, `wrap_line` (≤ 26 ký tự, không tách từ ghép); `app/xvai/vi_font.py` | Trạm `caption` và bộ sinh ASS dùng lại hai module này |
| Chép lời | `faster-whisper==1.1.0` đã có trong `pyproject.toml` | Trạm `transcribe` không cần gói mới |
| Gói chưa có | `yt-dlp`, `scenedetect`, `auto-editor`, `json-repair`, `mediapipe` không có trong `pyproject.toml` và `uv.lock` | Đăng duyệt thêm gói (mục 6, dòng 2); trạm nào cũng có dự phòng khi thiếu gói |
| FFmpeg trên máy | 8.0.1, có `libx264`, `ass`, `subtitles`, `loudnorm`, `sidechaincompress`, `xfade`, `zoompan`, `silencedetect`, `scdet`; có `h264_nvenc` trong bản dựng nhưng **máy không có GPU NVIDIA** | Test NVENC trên máy chỉ kiểm lệnh sinh đúng và đường lùi về `libx264`; chạy thật cần thuê GPU (mục 6, dòng 5) |
| Máy | 20 luồng CPU, RAM 14 GB (trống khoảng 5 GB) | Test tích hợp dùng clip mẫu ngắn (3–10 giây); Whisper dùng model `small` khi test |

## 3. Hợp đồng chốt trong giai đoạn này

Ba hợp đồng là mức 3 vì mọi trạm và Giai đoạn 2 dựa vào chúng. Đổi sau khi đã merge thì phải có PR riêng và Đăng duyệt.

### 3.1. `job_context` và `job.json`

```
storage/xvai_jobs/<job_id>/
  job.json            trạng thái: inputs, trạm nào chạy/xong/lỗi/dùng dự phòng, thời gian, lỗi
  workspace_temp/     file trung gian của các trạm
  output/             v1.mp4 … vN.mp4, v1.jpg, timeline_v1.json, subtitles_v1.ass, caption.txt, metadata.json
```

- `job_id`: UUID4; thư mục gốc lấy từ cấu hình `xvai_jobs_dir` (mặc định `storage/xvai_jobs`).
- Dữ liệu trạm nằm trong `ctx.data[<tên trạm>]`, là dict chỉ chứa kiểu JSON được (đường dẫn ghi dạng **tương đối với thư mục job**). Nhờ vậy `job.json` lưu được toàn bộ trạng thái, và chạy lại từ trạm lỗi chỉ cần đọc `job.json`.
- Mọi đường dẫn đi qua `ctx.resolve(rel)`: chặn đường dẫn tuyệt đối, chặn `..`, chặn symlink trỏ ra ngoài thư mục job.

### 3.2. Trạm

- Một trạm là một hàm `run(ctx: JobContext, params: dict) -> StationResult`, đăng ký bằng `@station("ingest")`.
- `StationResult` có `fallback: str | None` (tên phương án dự phòng đã dùng, ví dụ `"silencedetect"`) và `notes: list[str]` (ghi chú cho người dùng, tiếng Việt).
- Trạm ghi kết quả vào `ctx.data[name]`. Trạm không tự ghi `job.json`; bộ chạy ghi.
- Lỗi mà trạm tự lùi được thì không ném lỗi. Lỗi không lùi được thì ném `StationError(message_vi)`; bộ chạy ghi lỗi vào `job.json` và dừng.

### 3.3. Timeline JSON (phiên bản 1)

Theo đề bài dòng 208–256, thêm bốn chỗ (đánh dấu ★), lý do ghi bên cạnh:

| Trường | Kiểu, ràng buộc | Ghi chú |
| :--- | :--- | :--- |
| ★ `version` | `1` | Để bộ dựng từ chối Timeline đời mới hơn nó |
| `canvas` | `width`, `height` ∈ [240, 3840], chẵn; `fps` ∈ {24, 25, 30, 60} | Mặc định 1080×1920@30 |
| `clips[]` | ≥ 1 phần tử; `src` tương đối, không `..`; `in` ≥ 0; `out` > `in`; `fit` ∈ {`cover`, `blur`, `crop`}; `crop_x` ∈ [0, 1], mặc định 0.5; `zoom` ∈ [0, 0.2], mặc định 0; `transition` ∈ {`none`, `fade`, `slideleft`, `wipeleft`}, mặc định `none`; ★ `transition_duration` ∈ [0.1, 1.0], mặc định 0.3 | Ảnh (`.jpg`, `.png`, `.webp`) dùng `in`=0, `out`= số giây hiển thị |
| ★ `clips[].layout` | `full` (mặc định) hoặc `split` (trên/dưới) kèm `src_b`, `in_b`, `out_b` cùng độ dài | Cho mẫu "So sánh trước/sau" |
| `audio` | `voice` (tùy chọn), `music` (tùy chọn), `source_volume` ∈ [0, 1] mặc định 0, `music_volume` ∈ [0, 1] mặc định 0.15, `auto_ducking` mặc định true; ★ `loudness_lufs` mặc định −14 | |
| `texts[]` | `text` (NFC, không rỗng), `start` ≥ 0, `end` > `start`, `style` ∈ {`hook`, `title`, `caption`, `price`, `cta`, `label`}; `words[]` (chỉ với `caption`): `w`, `start`, `end`, nằm trong [`start`, `end`] của dòng | |
| `metadata` | dict tự do, có `template`, `variant` | Bộ dựng không đọc |

- Model pydantic ở `app/xvai/pipeline/timeline.py`. File `config/xvai/schemas/timeline.v1.schema.json` sinh từ model và được commit; test so khớp file với model để hai bên không lệch nhau.
- Độ dài video = tổng (`out` − `in`) của clip trừ phần chồng do chuyển cảnh. Chữ hay giọng dài hơn hình thì bộ dựng **không** tự kéo dài; trạm lập kế hoạch phải xếp đủ hình (bộ dựng không có logic nghiệp vụ).

## 4. Ràng buộc chung (áp cho mọi task)

- Code mới ở `app/xvai/`, test ở `test/xvai/`. File của repo gốc chỉ sửa ở: `app/services/task.py` (1 dòng, T1.4), `pyproject.toml` và `uv.lock` (thêm gói), `config.example.toml` (khóa mới), `compose.yaml` (T1.12).
- Gọi FFmpeg, ffprobe, yt-dlp, auto-editor bằng `subprocess.run([...], shell=False, timeout=...)`. Không ghép chuỗi lệnh. Tham số từ người dùng không bao giờ đứng ở vị trí tên tùy chọn (đường dẫn luôn qua `ctx.resolve`, link phải là `http(s)://`).
- Văn bản qua `vi_text.to_nfc` trước khi so sánh, đọc giọng, vẽ phụ đề.
- Prompt, mẫu dựng, mẫu kịch bản, từ khóa nổi bật, style ASS nằm trong `config/xvai/*.yaml`, không viết cứng trong code.
- Log bằng `loguru`, mỗi dòng có `job_id` và tên trạm. Không log khóa API hay nội dung `config.toml`.
- Test không gọi mạng và dịch vụ trả phí: LLM, `yt-dlp`, VieNeu đều giả lập. Test tích hợp cần FFmpeg thật thì đánh dấu `@pytest.mark.ffmpeg` (CI có FFmpeg qua `imageio-ffmpeg`, máy Đăng có FFmpeg 8).
- Clip mẫu cho test sinh bằng `scripts/xvai/make_samples.py` vào thư mục tạm của pytest, không commit video.
- Tên trạm, khóa YAML, tên hàm: tiếng Anh. Thông báo người dùng thấy (`notes`, `StationError`): tiếng Việt.
- Mỗi thẻ một nhánh `feat/t1-<số>-<tên>`, một PR vào `main`. Test đỏ trước, rồi mới code.

## 5. Chỗ cần soát kỹ (Review Focus)

Năm lỗi dễ gặp nhất mà test của từng task chưa tự bắt, kèm test được thêm vào task phụ trách:

1. **Tên file có dấu, dấu cách, dấu nháy, bắt đầu bằng `-`** (ví dụ `-clip sản phẩm 'mới'.mp4`): video vẫn dựng được, không bị FFmpeg hiểu thành tùy chọn. Test `test_render_handles_hostile_filenames` ở Task 3.3; `test_ingest_renames_to_safe_names` ở Task 5.1.
2. **Clip ngắn hơn đoạn cần dùng, hoặc clip không có luồng âm thanh**: không lỗi; `plan_sales` lặp hoặc giãn cảnh, bộ dựng tạo âm thanh câm. Test `test_render_clip_without_audio` (Task 3.3), `test_plan_fills_duration_with_short_clips` (Task 11.2).
3. **Ảnh dọc, ảnh ngang, video 16:9, video xoay 90° (metadata rotate)**: lấp khung đúng chế độ `fit`, không méo. Test `test_render_fit_modes_produce_canvas_size` (Task 3.3), `test_ingest_applies_rotation` (Task 5.1).
4. **Chữ dài (tên sản phẩm 60 ký tự, giá "1.299.000đ – Freeship toàn quốc")**: không tràn khung 1080 px, nằm trong vùng an toàn. Test `test_ass_long_text_stays_in_safe_zone` (Task 3.2).
5. **Chạy lại job lỗi giữa chừng**: không chạy lại trạm đã xong, không gọi LLM hay TTS trả phí lần hai. Test `test_resume_skips_done_stations` (Task 2.2).

---

## 6. Chỗ trống Đăng điền

Để trống cột "Đăng chốt" nghĩa là đồng ý đề xuất.

| # | Câu hỏi | Đề xuất | Đăng chốt |
| :--- | :--- | :--- | :--- |
| 1 | Duyệt kế hoạch này? | Duyệt sau khi Gemini phản biện | |
| 2 | Thêm gói Python: `yt-dlp` (Unlicense), `scenedetect` (BSD-3), `opencv-python-headless` (Apache-2.0/MIT, gói phụ của scenedetect), `json-repair` (MIT) | Có. Ghi vào bảng giấy phép ở `bối-cảnh.md` | Đồng ý cả bốn (07/12/2026). Bỏ `opencv-python` bản đầy đủ mà `scenedetect` kéo theo, chỉ giữ bản headless |
| 3 | Gói tùy chọn `mediapipe` (Apache-2.0, khoảng 100 MB) để tìm mặt cho `crop_x`; không cài thì lấy tâm khung | Chưa cài ở Giai đoạn 1; trạm `scenes` có chỗ nối sẵn, cài khi làm `reframe` | |
| 4 | `auto-editor` (Unlicense) cho `silence_cut` | Không thêm vào `pyproject` (bản mới là chương trình riêng); trạm dùng nếu máy có sẵn lệnh `auto-editor`, không có thì dùng `silencedetect` | |
| 5 | Thử `h264_nvenc` thật trên GPU thuê (RunPod hoặc Vast.ai, khoảng 0,3–0,5 USD/giờ, cần 1 giờ) | Để cuối giai đoạn, Đăng quyết lúc đó. Trên máy chỉ kiểm lệnh và đường lùi về `libx264` | Đăng tự thuê và chạy theo [hướng dẫn](../hướng-dẫn-thử-nvenc-gpu-thuê.md) (07/12/2026) |
| 6 | Giọng mặc định khi request API không ghi `voice_name` (hiện là giọng tiếng Trung của repo gốc) | Công thức mới mặc định `vieneu:Trúc Ly`; API cũ giữ nguyên để không phải sửa test gốc | |
| 7 | LLM mặc định cho trạm `script` (dòng 10 của `bối-cảnh.md`) | Dùng `llm_provider` đang đặt trong `config.toml`; không đặt thì dùng mẫu kịch bản. Chọn LLM thương mại ở Giai đoạn 2 khi có số liệu chi phí | |
| 8 | Nhạc nền cho các phiên bản hook | Dùng nhạc có sẵn trong `resource/songs/` của repo gốc (cần kiểm giấy phép từng bài trước khi bán); Giai đoạn 2 cho shop tải nhạc của mình | |
| 9 | Cách chạy kế hoạch | Mỗi task có người kiểm (`superpowers:subagent-driven-development`), vì các thẻ sau dựa vào hợp đồng của T1.1–T1.3 | |

## 7. Các thẻ

Thứ tự phụ thuộc: T1.1 → T1.2 → T1.3 → T1.4; T1.5–T1.10 chỉ cần T1.1 và T1.2 nên làm song song được (mỗi lúc một công cụ code, theo [phân-công.md](../phân-công.md) mục 8); T1.11 cần T1.3 và T1.10; T1.12 cần tất cả.

| Thẻ | Tên | Mức | Làm | Model · effort | Kiểm | Ước lượng |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| T1.1 | Hợp đồng lõi: `JobContext`, trạm, Timeline | 3 | Claude | Opus 5.5 · high | Antigravity · High | 1 ngày |
| T1.2 | Bộ chạy công thức YAML | 3 | Claude | Opus 5.5 · high | Antigravity · High | 1 ngày |
| T1.3 | Bộ dựng FFmpeg | 3 | Claude | Opus 5.5 · high | Antigravity · High | 2–3 ngày |
| T1.4 | Công tắc bộ dựng cho luồng cũ | 3 | Claude | Opus 5.5 · high | Antigravity · High | 1 ngày |
| T1.5 | Trạm `ingest` (file, `yt-dlp`) | 3 (lệnh với dữ liệu người dùng) | Claude | Opus 5.5 · high | Antigravity · High | 1–2 ngày |
| T1.6 | Trạm `silence_cut` | 2 | Codex hoặc `lam-theo-mau` | Sonnet 5.5 | Antigravity · Medium | 1 ngày |
| T1.7 | Trạm `scenes` | 2 | Codex hoặc `lam-theo-mau` | Sonnet 5.5 | Antigravity · Medium | 1 ngày |
| T1.8 | Trạm `transcribe` | 2 | Codex hoặc `lam-theo-mau` | Sonnet 5.5 | Antigravity · Medium | 1 ngày |
| T1.9 | Trạm `script` (LLM, mẫu dự phòng) | 3 (prompt) | Claude | Opus 5.5 · high | Antigravity · High | 1–2 ngày |
| T1.10 | Trạm `tts` và `caption` (karaoke) | 3 (đồng bộ tiếng và chữ) | Claude | Opus 5.5 · high | Antigravity · High; Đăng nghe | 2 ngày |
| T1.11 | Trạm `plan_sales`, 5 mẫu dựng, nhiều phiên bản hook | 3 | Claude → Codex (mẫu 3–5) | Opus 5.5 · high; Sonnet 5.5 | Antigravity · High | 2–3 ngày |
| T1.12 | Công thức `ban_hang_tu_clip`, trạm `export`, CLI, API, nghiệm thu | 3 | Claude | Opus 5.5 · high | Antigravity · High (nghiệm thu) | 2 ngày |

Tổng khoảng 16–20 ngày làm việc, khớp tuần 3–6.

---

### T1.1. Hợp đồng lõi

**Xong khi:** test `test/xvai/pipeline/` xanh; `config/xvai/schemas/timeline.v1.schema.json` khớp model; `ctx.resolve` chặn được `..`, đường dẫn tuyệt đối và symlink ra ngoài.
**Nhìn thấy ở:** `uv run pytest -q test/xvai/pipeline`; file schema mở được trong VS Code.
**Ngoài phạm vi:** bộ chạy công thức, trạm thật, lưu S3.

#### Task 1.1: `JobContext`

**Files:**
- Create: `app/xvai/pipeline/__init__.py`, `app/xvai/pipeline/context.py`
- Test: `test/xvai/pipeline/__init__.py`, `test/xvai/pipeline/test_context.py`

**Interfaces:**
- Produces:
  - `class JobContext` (dataclass): `job_id: str`, `job_dir: Path`, `inputs: dict`, `data: dict[str, dict]`, `stations: dict[str, StationState]`.
  - `JobContext.create(root: Path, inputs: dict, job_id: str | None = None) -> JobContext`: tạo `job_dir`, `workspace_temp/`, `output/`, ghi `job.json`.
  - `JobContext.load(job_dir: Path) -> JobContext`.
  - `JobContext.save() -> None`: ghi `job.json` nguyên tử (ghi file tạm rồi `os.replace`).
  - `JobContext.resolve(rel: str) -> Path`; `JobContext.relpath(p: Path) -> str`; `JobContext.temp_dir(station: str) -> Path` (tạo `workspace_temp/<station>/`).
  - `class StationState` (dataclass): `status: Literal["pending","running","done","failed","skipped"]`, `started_at: str | None`, `ended_at: str | None`, `fallback: str | None`, `notes: list[str]`, `error: str | None`.
  - `class UnsafePathError(ValueError)`.

- [ ] **Step 1: Viết test đỏ**

```python
def test_create_writes_job_json_and_dirs(tmp_path):
    ctx = JobContext.create(tmp_path, {"product_name": "Áo thun"})
    assert (ctx.job_dir / "job.json").is_file()
    assert (ctx.job_dir / "workspace_temp").is_dir() and (ctx.job_dir / "output").is_dir()
    loaded = JobContext.load(ctx.job_dir)
    assert loaded.inputs == {"product_name": "Áo thun"} and loaded.job_id == ctx.job_id

def test_save_roundtrips_station_state(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    ctx.data["ingest"] = {"media": [{"path": "workspace_temp/ingest/a.mp4"}]}
    ctx.stations["ingest"] = StationState(status="done", fallback="ffmpeg", notes=["ghi chú"])
    ctx.save()
    again = JobContext.load(ctx.job_dir)
    assert again.data == ctx.data and again.stations["ingest"].fallback == "ffmpeg"

@pytest.mark.parametrize("rel", ["../x.mp4", "/etc/passwd", "a/../../b", "output/../../c"])
def test_resolve_rejects_escape(tmp_path, rel):
    ctx = JobContext.create(tmp_path, {})
    with pytest.raises(UnsafePathError):
        ctx.resolve(rel)

def test_resolve_rejects_symlink_outside(tmp_path):
    ctx = JobContext.create(tmp_path / "jobs", {})
    (ctx.job_dir / "link").symlink_to(tmp_path)
    with pytest.raises(UnsafePathError):
        ctx.resolve("link/x")

def test_save_is_atomic_json(tmp_path):
    ctx = JobContext.create(tmp_path, {"t": "Giá 199k"})
    ctx.save()
    assert json.loads((ctx.job_dir / "job.json").read_text("utf-8"))["inputs"]["t"] == "Giá 199k"
```

- [ ] **Step 2: Chạy thấy đỏ.** `uv run pytest -q test/xvai/pipeline/test_context.py` → `ModuleNotFoundError: app.xvai.pipeline`.
- [ ] **Step 3: Viết code** theo Interfaces. `resolve` dùng `(job_dir / rel).resolve()` rồi `is_relative_to(job_dir.resolve())`; từ chối `rel` tuyệt đối trước khi ghép. `job.json` ghi `ensure_ascii=False, indent=2`.
- [ ] **Step 4: Chạy thấy xanh.** Cùng lệnh → 8 passed.
- [ ] **Step 5: Commit.** `git commit -m "feat: JobContext và job.json cho đường ống trạm"`

#### Task 1.2: Giao diện trạm và sổ đăng ký

**Files:**
- Create: `app/xvai/pipeline/station.py`
- Test: `test/xvai/pipeline/test_station.py`

**Interfaces:**
- Consumes: `JobContext` (Task 1.1).
- Produces:
  - `@dataclass class StationResult: fallback: str | None = None; notes: list[str] = field(default_factory=list)`.
  - `class StationError(Exception)`: `message_vi: str`.
  - `StationFunc = Callable[[JobContext, dict], StationResult]`.
  - `station(name: str) -> Callable[[StationFunc], StationFunc]`: đăng ký; trùng tên thì `ValueError`.
  - `get_station(name: str) -> StationFunc`: không có thì `KeyError` kèm danh sách tên có sẵn.
  - `registered_stations() -> list[str]`.
  - `load_builtin_stations() -> None`: import `app.xvai.stations` (gói trống ở task này) để các trạm tự đăng ký.

- [ ] **Step 1: Test đỏ**

```python
def test_register_and_get(): 
    @station("demo_t12")
    def run(ctx, params): return StationResult(notes=["ok"])
    assert get_station("demo_t12") is run and "demo_t12" in registered_stations()

def test_duplicate_name_rejected():
    @station("demo_dup")
    def a(ctx, p): return StationResult()
    with pytest.raises(ValueError):
        station("demo_dup")(a)

def test_unknown_station_lists_known():
    with pytest.raises(KeyError, match="demo_t12"):
        get_station("khong_co")
```

- [ ] **Step 2–4:** chạy đỏ, viết code, chạy xanh (`uv run pytest -q test/xvai/pipeline/test_station.py`). Tạo `app/xvai/stations/__init__.py` rỗng.
- [ ] **Step 5: Commit.** `feat: giao diện trạm và sổ đăng ký trạm`

#### Task 1.3: Model Timeline và JSON Schema

**Files:**
- Create: `app/xvai/pipeline/timeline.py`, `config/xvai/schemas/timeline.v1.schema.json`, `scripts/xvai/export_timeline_schema.py`
- Test: `test/xvai/pipeline/test_timeline.py`, `test/xvai/data/timeline_mau.json` (Timeline mẫu của đề bài, thêm `version: 1`)

**Interfaces:**
- Produces: các model pydantic `Timeline`, `Canvas`, `Clip`, `AudioMix`, `TextItem`, `Word` đúng bảng ở mục 3.3 (`model_config = ConfigDict(extra="forbid")`; trường `in` đặt tên `in_` với `alias="in"`, `populate_by_name=True`); `load_timeline(data: dict | str | Path) -> Timeline` (ném `TimelineError` tiếng Việt, có đường dẫn trường lỗi); `dump_timeline(t: Timeline, path: Path) -> None` (dùng alias, `ensure_ascii=False`); `timeline_duration(t: Timeline) -> float`; `MEDIA_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}`.

- [ ] **Step 1: Test đỏ**

```python
def test_sample_from_spec_is_valid():
    t = load_timeline(DATA / "timeline_mau.json")
    assert t.canvas.width == 1080 and t.clips[0].in_ == 2.0 and t.texts[1].words[0].w == "Đây"

@pytest.mark.parametrize("patch, field", [
    ({"clips": []}, "clips"),
    ({"clips": [{"src": "../x.mp4", "in": 0, "out": 1}]}, "src"),
    ({"clips": [{"src": "/abs.mp4", "in": 0, "out": 1}]}, "src"),
    ({"clips": [{"src": "a.mp4", "in": 3, "out": 2}]}, "out"),
    ({"clips": [{"src": "a.mp4", "in": 0, "out": 1, "fit": "stretch"}]}, "fit"),
    ({"canvas": {"width": 1081, "height": 1920, "fps": 30}}, "width"),
    ({"texts": [{"text": "x", "start": 0, "end": 1, "style": "neon"}]}, "style"),
    ({"version": 2}, "version"),
    ({"bat_ky": 1}, "bat_ky"),
])
def test_invalid_timeline_rejected(patch, field):
    data = json.loads((DATA / "timeline_mau.json").read_text("utf-8")) | patch
    with pytest.raises(TimelineError, match=field):
        load_timeline(data)

def test_words_must_sit_inside_line(): ...  # word.end > text.end → TimelineError "words"
def test_split_layout_requires_src_b(): ...  # layout="split" thiếu src_b → TimelineError "src_b"
def test_text_is_nfc():  # chữ tổ hợp "Giá" → "Giá" sau load
    ...
def test_duration_subtracts_transitions():
    # 3 clip × 2 s, 2 lần fade 0.3 s → 5.4 s
    ...
def test_committed_schema_matches_model():
    committed = json.loads(SCHEMA.read_text("utf-8"))
    assert committed == Timeline.model_json_schema(by_alias=True)
```

- [ ] **Step 2: Chạy đỏ.** `uv run pytest -q test/xvai/pipeline/test_timeline.py`
- [ ] **Step 3: Viết code.** Ràng buộc chéo (out > in, words trong dòng, split cần `src_b`, độ dài `out_b - in_b` bằng `out - in`) viết bằng `model_validator(mode="after")`. `src` kiểm bằng validator: không tuyệt đối, không chứa phần `..`. Script `export_timeline_schema.py` ghi file schema.
- [ ] **Step 4: Chạy script rồi chạy test xanh.** `uv run python scripts/xvai/export_timeline_schema.py && uv run pytest -q test/xvai/pipeline` → toàn bộ passed.
- [ ] **Step 5: Commit.** `feat: hợp đồng Timeline JSON v1 kèm JSON Schema`

---

### T1.2. Bộ chạy công thức YAML

**Xong khi:** công thức mẫu với hai trạm giả chạy từ đầu đến cuối; `when` bỏ qua đúng bước; `${inputs.x}` và `${steps.<trạm>.<khóa>}` được thay; ô nhập sai kiểu bị từ chối bằng thông báo tiếng Việt; chạy lại job lỗi bỏ qua trạm đã xong.
**Nhìn thấy ở:** `uv run pytest -q test/xvai/pipeline/test_recipe.py test/xvai/pipeline/test_runner.py`; `job.json` của job thử có trạng thái từng trạm.
**Ngoài phạm vi:** hàng đợi Redis cho công thức (Giai đoạn 2), chạy song song nhiều trạm.

#### Task 2.1: Đọc và kiểm công thức

**Files:**
- Create: `app/xvai/pipeline/recipe.py`, `recipes/README.md` (một đoạn: công thức là gì, khóa nào bắt buộc)
- Test: `test/xvai/pipeline/test_recipe.py`, `test/xvai/data/recipes/demo.yaml`

**Interfaces:**
- Produces:
  - Model pydantic `Recipe` (`id`, `title`, `description`, `inputs: list[RecipeInput]`, `steps: list[RecipeStep]`), `RecipeInput` (`key`, `label`, `type` ∈ {`text`, `textarea`, `number`, `checkbox`, `select`, `files`}, `required=False`, `default`, `options`, `min`, `max`), `RecipeStep` (`use`, `with_: dict` alias `with`, `when: str | None`, `id: str | None`; `id` mặc định bằng `use`, phải duy nhất).
  - `load_recipe(path_or_id: str | Path, recipes_dir: Path = RECIPES_DIR) -> Recipe`; `id` chỉ chứa `[a-z0-9_]`.
  - `validate_inputs(recipe: Recipe, raw: dict) -> dict`: điền mặc định, ép kiểu (`number` → int/float trong [min, max], `checkbox` → bool), `select` phải thuộc `options`, `text`/`textarea` qua NFC; thiếu ô bắt buộc hoặc sai kiểu → `RecipeInputError(errors: dict[str, str])`, thông báo tiếng Việt theo `label`.
  - `RECIPES_DIR = Path("recipes")` (gốc repo).

- [ ] **Step 1: Test đỏ**: `test_load_demo_recipe`, `test_step_ids_must_be_unique`, `test_recipe_id_rejects_path` (`"../x"` → lỗi), `test_validate_inputs_fills_defaults` (`variants` mặc định 3), `test_validate_inputs_errors_in_vietnamese` (thiếu `product_name` → `errors["product_name"] == "Chưa điền «Tên sản phẩm»"`), `test_number_out_of_range` (`variants=9` với `max: 5` → lỗi), `test_select_must_be_option`.
- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit.** `feat: đọc và kiểm công thức YAML`

#### Task 2.2: Bộ chạy

**Files:**
- Create: `app/xvai/pipeline/runner.py`
- Test: `test/xvai/pipeline/test_runner.py`

**Interfaces:**
- Consumes: `JobContext`, `get_station`, `Recipe`, `validate_inputs`.
- Produces:
  - `render_template(value: Any, ctx: JobContext) -> Any`: thay `${inputs.k}` và `${steps.<id>.<khóa>}` đệ quy trong str/list/dict. Chuỗi chỉ gồm đúng một biểu thức thì giữ kiểu gốc (list, bool, int); biểu thức nằm giữa chữ thì đổi sang str. Biến không có → `StationError`. Không dùng `eval`.
  - `evaluate_when(expr: str | None, ctx) -> bool`: `None` → True; sau khi thay biến, giá trị falsy hoặc chuỗi `"false"`, `"0"`, `""` → False.
  - `run_recipe(recipe: Recipe, ctx: JobContext, on_progress: Callable[[str, StationState], None] | None = None) -> JobContext`: lần lượt từng bước; bước `done` hoặc `skipped` từ lần chạy trước thì bỏ qua; đặt `running` và lưu trước khi gọi trạm; xong thì `done` (lưu `fallback`, `notes`); `when` sai thì `skipped`; `StationError` thì `failed` kèm `error = message_vi`, lưu rồi ném lại; lỗi lạ thì `failed`, `error = "Lỗi hệ thống ở trạm <id>"`, log đủ traceback, ném lại.
  - `start_job(recipe_id: str, raw_inputs: dict, root: Path) -> JobContext` và `resume_job(job_dir: Path) -> JobContext` (đọc `recipe_id` từ `job.json`).

- [ ] **Step 1: Test đỏ** (trạm giả đăng ký trong `conftest.py` của thư mục này):

```python
def test_runs_steps_in_order_and_records_state(tmp_path): ...
    # demo.yaml: echo → upper; job.json có hai trạm "done", data["upper"]["text"] == "ÁO THUN"
def test_when_false_marks_skipped(tmp_path): ...
def test_template_keeps_type_for_single_expression(tmp_path): ...  # "${inputs.variants}" → 3 (int)
def test_template_missing_variable_fails_station(tmp_path): ...
def test_station_error_marks_failed_and_saves(tmp_path): ...  # job.json: status failed, error tiếng Việt
def test_resume_skips_done_stations(tmp_path):
    # trạm "tien" đếm số lần gọi; lần 1 trạm sau ném StationError; resume_job → "tien" vẫn chỉ gọi 1 lần
    ...
def test_progress_callback_called_for_each_state(tmp_path): ...
```

- [ ] **Step 2–4:** đỏ → code → xanh: `uv run pytest -q test/xvai/pipeline`.
- [ ] **Step 5: Commit.** `feat: bộ chạy công thức, chạy lại từ trạm lỗi`

---

### T1.3. Bộ dựng FFmpeg

**Xong khi:** Timeline mẫu dựng ra MP4 1080×1920, H.264/AAC, 30 fps, độ dài lệch ≤ 1 khung; hai lần dựng cùng Timeline cùng md5; có `subtitles.ass` và `timeline.json` cạnh video; chọn `h264_nvenc` mà máy không có GPU thì tự lùi về `libx264` và ghi log; video 30 giây dựng dưới 2 phút trên máy Đăng (ghi số giây vào PR).
**Nhìn thấy ở:** `uv run python -m app.xvai.render test/xvai/data/timeline_mau.json /tmp/ra.mp4` (sau khi `make_samples.py` sinh clip); mở video bằng trình phát.
**Ngoài phạm vi:** `zoompan` phức tạp hơn phóng đều; chuyển cảnh ngoài 4 loại ở mục 3.3; khung giá động có hoạt ảnh (dùng hiệu ứng hiện dần của ASS).

#### Task 3.1: Lệnh FFmpeg từ Timeline (hàm thuần)

**Files:**
- Create: `app/xvai/render/__init__.py`, `app/xvai/render/command.py`
- Test: `test/xvai/render/__init__.py`, `test/xvai/render/test_command.py`

**Interfaces:**
- Consumes: `Timeline`, `MEDIA_IMAGE_EXT` (Task 1.3).
- Produces:
  - `@dataclass class MediaInfo: duration: float; width: int; height: int; has_audio: bool; rotation: int = 0`.
  - `build_ffmpeg_args(t: Timeline, base_dir: Path, media: dict[str, MediaInfo], ass_path: Path | None, out_path: Path, encoder: str, ffmpeg_bin: str = "ffmpeg") -> list[str]`.
  - `ENCODER_ARGS: dict[str, list[str]]`: `libx264` → `["-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p"]`; `h264_nvenc` → `["-c:v","h264_nvenc","-preset","p5","-cq","21","-pix_fmt","yuv420p"]`.

Quy tắc dựng lệnh (bộ dựng không tự quyết gì khác):
- Mỗi clip một đầu vào: video dùng `-ss <in> -t <out-in> -i <path>`; ảnh dùng `-loop 1 -t <dài> -i <path>`. Đường dẫn luôn là tuyệt đối (`base_dir / src` đã `resolve`), nên tên file bắt đầu bằng `-` không bị hiểu thành tùy chọn.
- Mỗi clip qua: `fit=cover` → `scale=W:H:force_original_aspect_ratio=increase,crop=W:H:(iw-W)*crop_x:(ih-H)/2`; `fit=crop` giống `cover` nhưng `crop_x` lấy từ Timeline; `fit=blur` → tách hai nhánh: nền `scale` tràn khung + `boxblur=20:2`, hình chính `scale` vừa khung, `overlay` giữa; `zoom>0` → `zoompan` phóng đều từ 1 tới `1+zoom` trong độ dài clip; cuối cùng `fps`, `setsar=1`, `format=yuv420p`, `settb=AVTB`.
- `layout=split`: hai nửa W×H/2 xếp bằng `vstack`.
- Nối cảnh: không có chuyển cảnh thì `concat`; có thì `xfade=transition=<loại>:duration=d:offset=<mốc>` nối dần, mốc tính bằng tổng độ dài trước đó trừ phần chồng (`fade`→`fade`, `slideleft`, `wipeleft`).
- Phụ đề: `ass=<đường dẫn>:fontsdir=resource/fonts`, đường dẫn được thoát ký tự `\`, `:`, `'` theo cú pháp filtergraph.
- Âm thanh: tiếng gốc từng clip (clip không có tiếng hay ảnh thì `anullsrc` đúng độ dài) nối theo cùng mốc, nhân `source_volume`; giọng; nhạc `-stream_loop -1` cắt theo độ dài video, nhân `music_volume`; `auto_ducking` và có giọng → `sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300` với nhạc là luồng bị nén; `amix=inputs=n:normalize=0`; cuối cùng `loudnorm=I=<loudness_lufs>:TP=-1.5:LRA=11`, `aresample=48000`.
- Đầu ra: `-map [v] -map [a]`, `ENCODER_ARGS[encoder]`, `-c:a aac -b:a 192k`, `-r fps`, `-t <timeline_duration>`, `-movflags +faststart`, `-map_metadata -1`, `-fflags +bitexact`, `-flags:v +bitexact`, `-flags:a +bitexact`, `-threads 4`, `-y`.

- [ ] **Step 1: Test đỏ** (chỉ kiểm danh sách tham số, không chạy FFmpeg):
  - `test_args_is_list_of_str_and_no_shell_chars_needed`: mọi phần tử là `str`; có `"-filter_complex"`; phần tử cuối là `str(out_path)`.
  - `test_video_input_uses_trim_window`: clip `in=2, out=4.8` → có `["-ss","2.000","-t","2.800"]` ngay trước `-i <path>`.
  - `test_image_input_loops`: `.png` → `["-loop","1","-t", ...]`.
  - `test_hostile_filename_is_absolute_path`: `src="-x 'y'.mp4"` → phần tử sau `-i` bắt đầu bằng `/`.
  - `test_fit_blur_has_boxblur_and_overlay`, `test_fit_cover_uses_crop_x` (crop_x=0.2 → chuỗi `(iw-1080)*0.2`).
  - `test_xfade_offsets`: 3 clip × 2 s, `fade` 0.3 s → `offset=1.700` và `offset=3.400`.
  - `test_ducking_only_with_voice_and_music`; `test_loudnorm_target`: `I=-14`.
  - `test_encoder_args_nvenc`: `encoder="h264_nvenc"` → có `"h264_nvenc"`, không có `"libx264"`.
  - `test_bitexact_flags_present`; `test_ass_path_escaped`: đường dẫn có `:` và `'` được thoát.
- [ ] **Step 2–4:** đỏ → code → xanh: `uv run pytest -q test/xvai/render/test_command.py`.
- [ ] **Step 5: Commit.** `feat: dựng lệnh FFmpeg từ Timeline JSON`

#### Task 3.2: Phụ đề ASS từ Timeline

**Files:**
- Create: `app/xvai/render/ass.py`, `config/xvai/ass_styles.yaml`
- Test: `test/xvai/render/test_ass.py`

**Interfaces:**
- Consumes: `TextItem`, `Word`, `Canvas`; `app.xvai.subtitle_wrap.wrap_line`; `app.xvai.vi_font`.
- Produces: `build_ass(t: Timeline, styles_path: Path = STYLES_PATH) -> str`; `write_ass(t, path: Path) -> Path`; `SAFE_ZONE` đọc từ YAML.

`config/xvai/ass_styles.yaml` (giá trị đầu tiên, chỉnh sau khi xem video):

```yaml
font: "Be Vietnam Pro"
safe_zone: {top: 0.10, bottom: 0.22, left: 0.06, right: 0.06}   # tỉ lệ khung; đáy chừa cụm nút TikTok/Reels/Shopee
max_line_chars: 26
styles:
  hook:    {size: 88, bold: true, color: "&H00FFFFFF", outline: 6, shadow: 2, align: 8, margin_v_ratio: 0.14}
  title:   {size: 64, bold: true, color: "&H00FFFFFF", outline: 4, shadow: 1, align: 8, margin_v_ratio: 0.22}
  caption: {size: 72, bold: true, color: "&H00FFFFFF", highlight: "&H0000F0FF", outline: 5, shadow: 2, align: 2, margin_v_ratio: 0.26}
  price:   {size: 96, bold: true, color: "&H0000F0FF", box: "&H800000FF", outline: 0, align: 5, margin_v_ratio: 0.0}
  cta:     {size: 70, bold: true, color: "&H00FFFFFF", box: "&H8000A5FF", outline: 0, align: 2, margin_v_ratio: 0.32}
  label:   {size: 34, bold: false, color: "&H80FFFFFF", outline: 1, shadow: 0, align: 7, margin_v_ratio: 0.04}
highlight_keywords: ["freeship", "giảm", "sale", "đ", "k", "%", "miễn phí", "tặng"]
```

- Dòng `caption` có `words`: mỗi từ một thẻ `{\kf<centi-giây>}`; ASS tô màu `SecondaryColour` → `PrimaryColour` theo thời gian, nên từ đang đọc đổi màu (karaoke). Từ khớp `highlight_keywords` (so khớp sau NFC, không phân biệt hoa thường) thêm `{\fscx115\fscy115\c&H0000F0FF&}`.
- Chữ dài hơn `max_line_chars` thì ngắt bằng `wrap_line` (không tách từ ghép), nối dòng bằng `\N`. Cỡ chữ tự giảm 10% mỗi lần (tối đa 3 lần) khi bề rộng ước tính (`số ký tự × size × 0,55`) vượt khung trừ lề an toàn.
- `PlayResX/PlayResY` bằng `canvas`; lề trái/phải từ `safe_zone`.

- [ ] **Step 1: Test đỏ**: `test_ass_header_matches_canvas`; `test_karaoke_tags_sum_to_line_duration` (tổng `\kf` = (end−start)×100 ± 1); `test_keyword_highlight` ("199.000đ" và "Freeship" có `\fscx115`); `test_compound_not_split` ("sản phẩm" không bị tách giữa `\N`); `test_ass_long_text_stays_in_safe_zone` (tên 60 ký tự → mọi dòng ≤ 26 ký tự và bề rộng ước tính ≤ 1080×(1−0,12)); `test_nfc_output`; `test_label_style_present_when_label_text`.
- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit.** `feat: phụ đề ASS karaoke từ Timeline`

#### Task 3.3: Chạy bộ dựng

**Files:**
- Create: `app/xvai/render/runner.py`, `app/xvai/render/__main__.py`, `app/xvai/render/probe.py`
- Test: `test/xvai/render/test_render_integration.py` (đánh dấu `@pytest.mark.ffmpeg`), `test/xvai/conftest.py` (fixture `sample_media` gọi `make_samples.py` vào `tmp_path_factory`, đăng ký marker `ffmpeg`)

**Interfaces:**
- Consumes: `build_ffmpeg_args`, `write_ass`, `Timeline`, `dump_timeline`.
- Produces:
  - `probe(path: Path) -> MediaInfo` (ffprobe JSON, `shell=False`, timeout 30 s).
  - `pick_encoder(preferred: str | None) -> str`: đọc `config.app["video_codec"]` khi `preferred=None`; kiểm encoder bằng một lần mã hóa thử 1 khung `color=black:s=64x64` (kết quả lưu cache trong tiến trình); hỏng thì trả `"libx264"` và log `warning`.
  - `@dataclass class RenderResult: video: Path; ass: Path | None; timeline: Path; encoder: str; seconds: float`.
  - `render_timeline(t: Timeline, base_dir: Path, out_path: Path, encoder: str | None = None, timeout: int = 900) -> RenderResult`: ghi `timeline_<tên>.json` và `subtitles_<tên>.ass` cạnh `out_path`, chạy FFmpeg, FFmpeg lỗi thì ném `RenderError` kèm lệnh đầy đủ và 4.000 ký tự cuối của stderr (ghi vào log job theo `quy-trình.md` mục 7).
  - CLI: `python -m app.xvai.render <timeline.json> <out.mp4> [--encoder X]`.

- [ ] **Step 1: Test đỏ** (mỗi test dựng video 3–6 giây, 360×640 để nhanh; một test 1080×1920):
  - `test_render_full_hd_outputs_spec`: ffprobe → 1080×1920, `h264`, `aac`, 30 fps, độ dài khớp `timeline_duration` ± 1/30.
  - `test_render_is_deterministic`: dựng hai lần → `hashlib.md5` bằng nhau.
  - `test_render_handles_hostile_filenames`: clip đổi tên thành `-clip sản phẩm 'mới'.mp4` → dựng thành công.
  - `test_render_clip_without_audio`: clip không tiếng + giọng → có luồng âm thanh, dài đúng.
  - `test_render_fit_modes_produce_canvas_size`: ảnh dọc, ảnh ngang, video ngang với `cover`, `blur`, `crop` → khung 360×640.
  - `test_render_with_subtitles_writes_ass_and_timeline`.
  - `test_pick_encoder_falls_back_without_gpu`: giả lập lần thử `h264_nvenc` trả mã lỗi → `"libx264"`.
  - `test_render_error_contains_stderr`: Timeline trỏ tới file hỏng → `RenderError` có chữ `ffmpeg`.
- [ ] **Step 2: Chạy đỏ.** `uv run pytest -q -m ffmpeg test/xvai/render`
- [ ] **Step 3: Viết code.**
- [ ] **Step 4: Chạy xanh**, rồi đo tốc độ: Timeline 30 giây (10 clip × 3 s, phụ đề karaoke, giọng, nhạc) bằng `time uv run python -m app.xvai.render …`; ghi số giây vào PR. Mục tiêu < 120 s.
- [ ] **Step 5: Commit.** `feat: bộ dựng FFmpeg chạy Timeline, lùi về libx264`

---

### T1.4. Công tắc bộ dựng cho luồng cũ

**Xong khi:** `xvai_render_backend = "ffmpeg"` trong `config.toml` thì `smoke_api.py` đạt với bộ dựng mới; đặt `"moviepy"` (mặc định) thì mọi test gốc vẫn xanh; log job ghi rõ dùng bộ dựng nào.
**Nhìn thấy ở:** log `storage/tasks/<id>/` có dòng `render backend: ffmpeg`; video ra từ smoke.
**Ngoài phạm vi:** gỡ MoviePy (Giai đoạn 2).

#### Task 4.1: `FfmpegTimelineBackend`

**Files:**
- Create: `app/xvai/render/legacy_backend.py`
- Modify: `app/services/task.py:56` (chỉ đổi `LocalMoviePyBackend()` thành `select_render_backend()`); `config.example.toml` (thêm `xvai_render_backend` cạnh các khóa `xvai_` ở dòng 724–728, kèm chú thích tiếng Việt)
- Test: `test/xvai/test_legacy_backend.py`

**Interfaces:**
- Consumes: `Timeline`, `render_timeline`, `probe`, `subtitle_wrap`; chữ ký `RenderBackend` (`app/services/render_backend.py:29,47`).
- Produces:
  - `select_render_backend() -> RenderBackend`: đọc `config.app.get("xvai_render_backend", "moviepy")`; giá trị lạ thì log cảnh báo và dùng MoviePy.
  - `class FfmpegTimelineBackend`: `combine_videos(...)` đúng chữ ký Protocol: xếp clip theo `video_concat_mode` (`random` dùng `random.Random(hash ổn định của danh sách đường dẫn)` để dựng lại ra cùng kết quả), cắt mỗi clip ≤ `max_clip_duration`, lặp danh sách cho tới khi đủ độ dài `audio_file`, ghi Timeline không chữ, không nhạc ra `combined_video_path` (MP4 thật, dựng bằng `render_timeline`); cập nhật `source_usage`, `used_video_paths`, gọi `progress_callback`. `generate_video(...)`: dựng Timeline một clip (`combined` đã có), `voice=audio_path`, nhạc theo `params.bgm_type`/`bgm_file_override` (tái dùng `app.services.video.get_bgm_file`), chữ đọc từ `subtitle_path` (SRT) thành `texts` style `caption` (không có `words`); trả `True` nếu nhạc trộn được.

- [ ] **Step 1: Test đỏ**: `test_select_default_is_moviepy`; `test_select_ffmpeg`; `test_select_unknown_falls_back`; `test_combine_videos_fills_audio_length` (`@pytest.mark.ffmpeg`, 2 clip 2 s, audio 5 s → video ≥ 5 s); `test_combine_updates_usage_and_progress`; `test_generate_video_burns_srt_and_mixes_bgm` (ffprobe có âm thanh; `timeline_*.json` có `texts` style `caption`); `test_task_uses_selector` (kiểm `task._render_backend` được tạo từ `select_render_backend`).
- [ ] **Step 2–4:** đỏ → code → xanh. Chạy thêm toàn bộ test gốc: `uv run pytest -q test` (số test không giảm, 0 lỗi).
- [ ] **Step 5: Smoke.** Đặt `xvai_render_backend = "ffmpeg"` trong `config.toml` trên máy, chạy API rồi `uv run python scripts/xvai/smoke_api.py` → "ĐẠT". Dán kết quả vào PR.
- [ ] **Step 6: Commit.** `feat: công tắc chọn bộ dựng FFmpeg cho luồng cũ`

---

### T1.5. Trạm `ingest`

**Xong khi:** nhận đủ 8 đuôi file của M1 (`mp4, mov, webm, mkv, avi, jpg, png, webp`); file giả đuôi (ví dụ `.mp4` chứa HTML) bị từ chối bằng thông báo tiếng Việt; video không phải H.264/AAC CFR hoặc có xoay được chuẩn hóa về H.264/AAC 30 fps; link tải qua `yt-dlp` (test giả lập); không có `yt-dlp` thì bỏ link kèm ghi chú, vẫn chạy với file; `ctx.data["ingest"]["media"]` có thông số từng file.
**Nhìn thấy ở:** `job.json` của job chạy thử; thư mục `workspace_temp/ingest/`.
**Ngoài phạm vi:** tải livestream dài (Giai đoạn 3), lưu S3, giới hạn dung lượng theo gói (Giai đoạn 2).

#### Task 5.1: Nhận file

**Files:**
- Create: `app/xvai/stations/ingest.py`, `config/xvai/ingest.yaml` (đuôi cho phép, chữ ký magic bytes, dung lượng tối đa mặc định 2 GB, `max_links: 10`, timeout)
- Test: `test/xvai/stations/__init__.py`, `test/xvai/stations/test_ingest.py`

**Interfaces:**
- Consumes: `JobContext`, `@station`, `probe` (Task 3.3).
- Produces: trạm `ingest`, `params`: `files: list[str]` (đường dẫn tuyệt đối tới file người dùng đã tải lên, do API/CLI đặt), `links: str | list[str]` (nhiều dòng). Ghi `ctx.data["ingest"] = {"media": [{"path": rel, "kind": "video"|"image", "duration": float, "width": int, "height": int, "fps": float, "has_audio": bool, "source": "file"|"link", "original_name": str}], "rejected": [{"name": str, "reason_vi": str}]}`. Không còn file nào hợp lệ → `StationError("Không có clip hay ảnh nào dùng được")`.
- Hàm phụ: `sniff_kind(path: Path) -> str | None` (đọc 32 byte đầu), `safe_name(i: int, ext: str) -> str` (đổi tên thành `src_<i:02d>.<ext>`, giữ tên gốc trong `original_name`), `normalize_video(src: Path, dst: Path) -> Path` (`libx264 -preset veryfast -crf 20`, `-r 30`, `aac 48k`, áp metadata xoay; bỏ qua nếu đã là H.264/AAC, 30 fps, không xoay).

- [ ] **Step 1: Test đỏ**: `test_accepts_all_allowed_types` (8 file mẫu sinh từ `sample_media`); `test_rejects_fake_extension`; `test_ingest_renames_to_safe_names` (tên `-a 'b'.mp4` → `src_00.mp4`, `original_name` giữ tên cũ); `test_ingest_applies_rotation` (clip có `rotate=90` → width/height đổi chỗ sau chuẩn hóa); `test_skips_normalize_when_already_ok` (giả lập `subprocess.run` → không gọi mã hóa); `test_all_rejected_raises_station_error`; `test_oversize_rejected` (giới hạn đặt nhỏ trong test).
- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit.** `feat: trạm ingest nhận file, kiểm magic bytes, chuẩn hóa codec`

#### Task 5.2: Tải link bằng `yt-dlp`

**Files:**
- Modify: `app/xvai/stations/ingest.py`, `pyproject.toml`, `uv.lock` (thêm `yt-dlp`, sau khi Đăng duyệt dòng 2 mục 6), `docs/xvai/bối-cảnh.md` (bảng giấy phép, các gói của dòng 2)
- Test: `test/xvai/stations/test_ingest_links.py`

**Interfaces:**
- Produces: `download_link(url: str, dest_dir: Path, timeout: int) -> Path`; gọi `yt_dlp.YoutubeDL` (thư viện, không gọi lệnh) với `format="bv*[height<=1920]+ba/b"`, `merge_output_format="mp4"`, `outtmpl=str(dest_dir / "link_%(autonumber)02d.%(ext)s")`, `noplaylist=True`, `max_filesize`, `socket_timeout`; chỉ nhận `http://` hoặc `https://`, từ chối địa chỉ `localhost`, IP nội bộ (`ipaddress.ip_address(...).is_private`, `is_loopback`, `is_link_local`) để chống SSRF.

- [ ] **Step 1: Test đỏ** (giả lập `yt_dlp.YoutubeDL`): `test_link_downloaded_and_probed`; `test_rejects_non_http_scheme` (`file:///etc/passwd`, `-o x`); `test_rejects_private_hosts` (`http://127.0.0.1/a`, `http://192.168.1.2/a`, `http://[::1]/`); `test_missing_ytdlp_skips_links_with_note` (giả lập `ImportError` → `fallback == "khong_tai_link"`, `notes` tiếng Việt, file vẫn xử lý); `test_download_error_keeps_other_media`.
- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit.** `feat: trạm ingest tải link qua yt-dlp, chặn địa chỉ nội bộ`

---

### T1.6. Trạm `silence_cut`

**Xong khi:** đoạn nói mẫu 60 giây có 20% im lặng rút ngắn ≥ 15%; không cắt vào giữa từ (lề mặc định 0,15 s mỗi bên); có `auto-editor` thì dùng, không có thì dùng `silencedetect`; clip không có tiếng thì giữ nguyên.
**Nhìn thấy ở:** `ctx.data["silence_cut"]["saved_seconds"]` trong `job.json`.

**Files:**
- Create: `app/xvai/stations/silence_cut.py`, `config/xvai/silence_cut.yaml` (`threshold_db: -35`, `min_silence: 0.4`, `margin: 0.15`)
- Test: `test/xvai/stations/test_silence_cut.py` (dữ liệu: `make_samples.py` thêm hàm `make_speech_with_gaps(path, total=60, silence_ratio=0.2)` dùng `sine` 300 Hz xen `anullsrc`)

**Interfaces:**
- Consumes: `ctx.data["ingest"]["media"]`.
- Produces: `detect_silences(path: Path, threshold_db: float, min_silence: float) -> list[tuple[float, float]]` (chạy `silencedetect`, đọc stderr); `keep_ranges(duration: float, silences, margin: float) -> list[tuple[float, float]]` (hàm thuần); trạm `silence_cut` ghi file đã cắt vào `workspace_temp/silence_cut/` (dùng `select`/`aselect` hoặc nối các đoạn bằng concat demuxer), cập nhật `ctx.data["silence_cut"] = {"media": [... cùng dạng ingest ...], "saved_seconds": float}`. Trạm sau đọc `silence_cut.media` nếu có, không thì `ingest.media` (hàm `current_media(ctx) -> list[dict]` đặt ở `app/xvai/pipeline/media.py`, dùng chung cho mọi trạm).

- [ ] **Step 1: Test đỏ**: `test_keep_ranges_applies_margin_and_merges` (hàm thuần, 4 ca); `test_detect_silences_on_sample` (`ffmpeg`); `test_cut_saves_at_least_15_percent` (`ffmpeg`, mẫu 60 s/20%); `test_no_audio_clip_unchanged`; `test_uses_auto_editor_when_available` (giả lập `shutil.which` + `subprocess.run`, kiểm danh sách tham số có `--margin`); `test_current_media_prefers_latest_station`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: trạm silence_cut, dự phòng silencedetect`.

### T1.7. Trạm `scenes`

**Xong khi:** mỗi video được chia thành các cảnh ≤ `max_shot` giây (mặc định 3,5); có `scenedetect` thì dùng `ContentDetector`, không có thì dùng bộ lọc `scdet` của FFmpeg, cả hai hỏng thì chia đều; ảnh là một cảnh; mỗi cảnh có `crop_x` (0,5 khi chưa có `mediapipe`).
**Files:** Create `app/xvai/stations/scenes.py`; Modify `pyproject.toml`, `uv.lock` (`scenedetect`, `opencv-python-headless`); Test `test/xvai/stations/test_scenes.py`.
**Interfaces:**
- Produces: `split_long(ranges: list[tuple[float,float]], max_shot: float, min_shot: float = 0.8) -> list[tuple[float,float]]` (hàm thuần: cảnh dài chia đều, cảnh < `min_shot` gộp vào cảnh trước); `detect_cuts(path: Path) -> tuple[list[float], str]` (trả mốc cắt và tên phương pháp `"pyscenedetect"`/`"scdet"`/`"chia_deu"`); `ctx.data["scenes"] = {"shots": [{"src": rel, "in": float, "out": float, "kind": "video"|"image", "crop_x": 0.5, "score": float}]}` (`score` là độ chuyển động trung bình, để `plan_sales` chọn cảnh mạnh làm hook; dùng `scdet` score hoặc 0).
- [ ] **Step 1: Test đỏ**: `test_split_long_respects_max_and_min` (6 ca); `test_detect_cuts_on_two_color_clip` (mẫu: 2 s đỏ rồi 2 s xanh → một mốc ở 2,0 ± 0,1); `test_falls_back_to_scdet_without_scenedetect` (giả lập `ImportError`); `test_falls_back_to_even_split_when_ffmpeg_fails`; `test_image_is_single_shot`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: trạm scenes, dự phòng scdet và chia đều`.

### T1.8. Trạm `transcribe`

**Xong khi:** clip có tiếng nói được chép lời kèm mốc từng từ (faster-whisper, `language="vi"`, `word_timestamps=True`, `initial_prompt` từ YAML); model đặt trong cấu hình (mặc định `small` trên CPU, `large-v3` khi có GPU); không có model hoặc lỗi thì bỏ qua kèm ghi chú (công thức bán hàng không bắt buộc có lời gốc).
**Files:** Create `app/xvai/stations/transcribe.py`, `config/xvai/transcribe.yaml` (`model_cpu: small`, `model_gpu: large-v3`, `initial_prompt: "freeship, voucher, combo, sale, livestream, chốt đơn, giỏ hàng, size, ship COD"`, `vad_filter: true`); Test `test/xvai/stations/test_transcribe.py`.
**Interfaces:**
- Produces: `ctx.data["transcribe"] = {"segments": [{"src": rel, "start": float, "end": float, "text": str, "words": [{"w": str, "start": float, "end": float}]}]}`, chữ đã NFC; `load_model(name: str)` có cache trong tiến trình.
- [ ] **Step 1: Test đỏ** (giả lập `WhisperModel.transcribe` trả 2 đoạn): `test_segments_and_words_mapped`; `test_text_is_nfc`; `test_initial_prompt_from_yaml`; `test_model_choice_cpu_vs_gpu` (giả lập `ctranslate2.get_cuda_device_count`); `test_missing_model_skips_with_note`; `test_clip_without_audio_skipped`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: trạm transcribe, mốc từng từ`.

---

### T1.9. Trạm `script`

**Xong khi:** có LLM: trả JSON đúng cấu trúc (N hook < 70 ký tự, 3–6 câu thân bài, 1 CTA, caption < 150 ký tự, 3–5 hashtag); LLM trả JSON hỏng thì sửa bằng `json-repair`, vẫn hỏng thì gọi lại 1 lần, vẫn hỏng thì dùng mẫu; không có LLM vẫn ra kịch bản hoàn chỉnh từ mẫu theo ngành hàng; độ dài lời đọc khớp thời lượng mục tiêu (15 ký tự/giây ± 20%).
**Nhìn thấy ở:** `ctx.data["script"]` trong `job.json`; `fallback` là `"mau"` khi không có LLM.
**Ngoài phạm vi:** soát từ khóa sàn (M7, trạm `compliance`, Giai đoạn 2); chọn LLM thương mại (mục 6, dòng 7).

#### Task 9.1: Kiểm kịch bản và mẫu dự phòng

**Files:**
- Create: `app/xvai/stations/script.py`, `config/xvai/kich_ban_mau.yaml` (mẫu cho 6 ngành: `thoi_trang`, `my_pham`, `do_gia_dung`, `thuc_pham`, `dien_tu`, `chung`; mỗi ngành ≥ 6 hook, 8 câu thân bài, 4 CTA, có chỗ thay `{product}`, `{price}`, `{highlight_1}`…)
- Test: `test/xvai/stations/test_script.py`

**Interfaces:**
- Produces:
  - Model `SalesScript`: `hooks: list[str]` (mỗi câu 1–69 ký tự, số câu = `variants`), `body: list[str]` (3–6), `cta: str`, `caption: str` (< 150), `hashtags: list[str]` (3–5, bắt đầu bằng `#`, không dấu cách); mọi chuỗi NFC, bỏ khoảng trắng thừa.
  - `parse_script(raw: str, variants: int) -> SalesScript` (dùng `json_repair.loads` khi `json.loads` hỏng; thiếu hook thì `ScriptInvalid`).
  - `template_script(product: str, price: str, highlights: list[str], variants: int, category: str | None, seed: int) -> SalesScript` (chọn ngành bằng từ khóa trong tên sản phẩm, ví dụ "áo", "váy" → thời trang; chọn câu bằng `random.Random(seed)`).
  - `target_chars(duration_s: float) -> int` → `round(duration_s * 15)`.
- [ ] **Step 1: Test đỏ**: `test_parse_valid_json`; `test_parse_repairs_trailing_comma_and_fence` (đầu vào có ```` ```json ```` và dấu phẩy thừa); `test_hook_over_70_rejected`; `test_hashtag_normalized` ("sale hot" → `#salehot`); `test_template_script_without_llm` (đủ mọi phần, `{product}` đã được thay); `test_template_is_deterministic_with_seed`; `test_template_category_by_keyword`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: kiểm kịch bản bán hàng và mẫu dự phòng`.

#### Task 9.2: Gọi LLM

**Files:**
- Create: `config/xvai/prompts.yaml` (system prompt và user prompt tiếng Việt; đề bài dòng 377 đặt tên `config/prompts.yaml`, mình để trong `config/xvai/` theo luật repo, ghi lý do trong PR)
- Modify: `app/xvai/stations/script.py`, `pyproject.toml`, `uv.lock` (`json-repair`)
- Test: `test/xvai/stations/test_script_llm.py`

**Interfaces:**
- Consumes: `app.services.llm._generate_response(prompt: str) -> str` (giả lập trong test).
- Produces: trạm `script`, `params`: `product`, `price`, `highlights` (chuỗi nhiều dòng), `variants` (1–5), `duration` (giây, mặc định 30), `category` (tùy chọn). Luồng: không cấu hình LLM (`llm_provider` rỗng hoặc thiếu khóa) → mẫu (`fallback="mau"`); có → gọi, `parse_script`, hỏng thì gọi lại 1 lần với câu nhắc sửa JSON, vẫn hỏng hoặc lỗi mạng → mẫu (`fallback="mau_sau_loi_llm"`, ghi `notes`). Ghi `ctx.data["script"] = SalesScript.model_dump() | {"source": "llm"|"mau"}`.
- Prompt (nội dung trong YAML, Đăng chỉnh được): vai người review thật, câu ngắn, giàu nhịp; khung Hook → nỗi đau → giải pháp → bằng chứng/ưu đãi → CTA; độ dài thân bài khoảng `target_chars(duration)` ký tự; chỉ trả JSON đúng khóa; không bịa giá hay khuyến mãi ngoài dữ liệu đã cho; không cam kết y tế, không so sánh hạ thấp thương hiệu khác.
- [ ] **Step 1: Test đỏ**: `test_no_llm_uses_template`; `test_llm_valid_json_used`; `test_llm_bad_json_retries_once_then_template` (giả lập trả rác 2 lần → gọi đúng 2 lần, `fallback == "mau_sau_loi_llm"`); `test_llm_exception_falls_back`; `test_prompt_contains_inputs_and_target_length` (prompt có tên sản phẩm, giá, `450` khi `duration=30`); `test_prompt_loaded_from_yaml`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** chạy thật một lần với LLM Đăng đã cấu hình (nếu có), dán JSON ra vào PR. **Step 6:** commit `feat: trạm script gọi LLM, sửa JSON, lùi về mẫu`.

---

### T1.10. Trạm `tts` và `caption`

**Xong khi:** mỗi câu kịch bản đọc thành một file riêng, đo thời lượng thật; ghép thành `voice_v<k>.wav` cho từng phiên bản hook (thân bài và CTA chỉ đọc một lần, dùng lại cho mọi phiên bản); mốc từng từ có được (Whisper chép lại audio của câu khi trạm `transcribe` bật cho giọng, không thì chia theo số âm tiết); phụ đề lệch giọng ≤ 0,15 s ở cuối video 30 giây; Đăng nghe một video.
**Nhìn thấy ở:** `workspace_temp/tts/`; `ctx.data["tts"]`, `ctx.data["caption"]`.

#### Task 10.1: Trạm `tts` đọc từng câu

**Files:**
- Create: `app/xvai/stations/tts.py`
- Test: `test/xvai/stations/test_tts_station.py`

**Interfaces:**
- Consumes: `ctx.data["script"]`; `app.services.voice.tts`, `app.xvai.tts_bridge.prepare_tts_text`, `synthesize_with_fallback`, `fallback_voices` (đọc chữ ký thật trong `tts_bridge.py` trước khi viết, không đổi chữ ký của chúng).
- Produces: trạm `tts`, `params`: `voice` (mặc định `vieneu:Trúc Ly`), `rate` ∈ [0.8, 1.3] (mặc định 1.0), `gap` (khoảng nghỉ giữa câu, mặc định 0.15 s). Ghi `ctx.data["tts"] = {"sentences": [{"id": "hook_1"|"body_1"|"cta", "text": str, "tts_text": str, "audio": rel, "duration": float, "voice_used": str}], "variants": [{"variant": k, "voice": rel, "duration": float, "timeline": [{"id": str, "start": float, "end": float}]}]}`. Câu đọc lỗi qua mọi giọng dự phòng → khoảng lặng dài `len(text)/15` giây (`fallback="khong_giong"`).
- `measure_duration(path: Path) -> float` dùng ffprobe; ghép bằng FFmpeg concat (`shell=False`), `aresample=48000`.
- [ ] **Step 1: Test đỏ** (giả lập `voice.tts` tạo file sine có độ dài theo số ký tự): `test_each_sentence_one_file`; `test_body_and_cta_synthesized_once_for_all_variants` (3 hook → số lần gọi = 3 + số câu thân bài + 1); `test_variant_timeline_is_contiguous_with_gaps`; `test_variant_duration_matches_wav` (± 0,02 s, `ffmpeg`); `test_tts_text_normalized_subtitle_keeps_original` ("199k" → `tts_text` có "một trăm chín mươi chín nghìn", `text` giữ "199k"); `test_all_voices_fail_gives_silence_with_note`; `test_rate_out_of_range_rejected`.
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: trạm tts đọc từng câu, dùng lại thân bài cho mọi phiên bản`.

#### Task 10.2: Trạm `caption` (mốc từng từ)

**Files:**
- Create: `app/xvai/stations/caption.py`, `app/xvai/syllable_timing.py`
- Test: `test/xvai/stations/test_caption.py`, `test/xvai/test_syllable_timing.py`

**Interfaces:**
- Consumes: `ctx.data["tts"]`; `subtitle_wrap.segment`, `wrap_line`; faster-whisper qua `app.xvai.stations.transcribe.load_model` (tùy chọn).
- Produces:
  - `split_by_syllables(text: str, start: float, end: float) -> list[dict]` (hàm thuần: tiếng Việt mỗi âm tiết là một từ chính tả; chia thời gian theo số ký tự nguyên âm của từng âm tiết, tối thiểu 0,08 s; dấu câu dính vào từ trước).
  - trạm `caption`, `params`: `align` ∈ {`whisper`, `syllable`} (mặc định `syllable` trên CPU; `whisper` thì chép lại từng file câu và ghép mốc từ vào chữ gốc theo thứ tự, lệch số từ thì lùi về `syllable` cho câu đó). Ghi `ctx.data["caption"] = {"variants": [{"variant": k, "lines": [{"text": str, "start": float, "end": float, "words": [...]}]}]}`; mỗi dòng ≤ 26 ký tự, không tách từ ghép, chia theo `wrap_line` rồi phân mốc từ cho từng dòng.
- [ ] **Step 1: Test đỏ**: `test_split_by_syllables_covers_range` (tổng khớp [start, end], từ không chồng nhau); `test_split_keeps_punctuation_with_word`; `test_lines_max_26_chars_no_compound_split` (dùng dữ liệu `test/xvai/data/cau_ban_hang.yaml`); `test_words_inside_lines`; `test_whisper_alignment_maps_to_original_words` (giả lập Whisper trả "199.000" cho "199k" → dòng phụ đề vẫn là "199k"); `test_whisper_mismatch_falls_back_to_syllable`; `test_end_drift_under_150ms` (`ffmpeg`, giọng giả 30 s: `end` của từ cuối so với `duration` của wav ≤ 0,15 s).
- [ ] **Step 2–4:** đỏ → code → xanh. **Step 5:** commit `feat: trạm caption, mốc từng từ cho karaoke`.

---

### T1.11. `plan_sales`, 5 mẫu dựng, nhiều phiên bản hook

**Xong khi:** với cùng đầu vào, trạm xuất N Timeline hợp lệ (N = `variants`), mỗi bản khác câu hook, khác nhạc (khi có ≥ 2 bài), khác thứ tự B-roll; chạy lại với cùng `job_id` ra Timeline giống hệt; 5 mẫu `hook_can_canh`, `review_chan_that`, `so_sanh_truoc_sau`, `top_3_ly_do`, `flash_sale` đều dựng ra video đúng thông số.
**Nhìn thấy ở:** `output/timeline_v1.json` … `timeline_vN.json`; 5 video mẫu (mỗi mẫu một bản) dán ảnh khung hình vào PR.

#### Task 11.1: Định dạng mẫu dựng

**Files:**
- Create: `app/xvai/templates.py`, `config/xvai/mau_dung/hook_can_canh.yaml`, `config/xvai/mau_dung/review_chan_that.yaml`
- Test: `test/xvai/test_templates.py`

**Interfaces:**
- Produces: model `SalesTemplate`: `id`, `title_vi`, `canvas` (mặc định 1080×1920@30), `hook: {max_seconds: 3.0, style: "hook", pick: "highest_score"}`, `body: {fit: "cover"|"blur", zoom: float, transition: str, max_shot: float, order: "shuffle"|"as_is"}`, `price: {show: bool, at: "after_hook"|"before_cta", seconds: float}`, `cta: {style: "cta", min_seconds: float}`, `extras: {numbered: bool, countdown: bool, split_compare: bool}`, `audio: {source_volume: float, music_volume: float}`; `load_template(id: str) -> SalesTemplate` (id chỉ `[a-z0-9_]`); `list_templates() -> list[str]`.
- [ ] **Step 1: Test đỏ**: `test_load_two_templates`; `test_unknown_template_lists_known`; `test_template_id_rejects_path`; `test_template_fields_validated`.
- [ ] **Step 2–4, 5:** đỏ → code → xanh → commit `feat: định dạng mẫu dựng bán hàng`.

#### Task 11.2: Trạm `plan_sales`

**Files:**
- Create: `app/xvai/stations/plan_sales.py`
- Test: `test/xvai/stations/test_plan_sales.py`

**Interfaces:**
- Consumes: `current_media`, `ctx.data["scenes"]` (không có thì coi mỗi media là một cảnh), `ctx.data["tts"]["variants"]`, `ctx.data["caption"]["variants"]`, `ctx.data["script"]`, `SalesTemplate`, `Timeline`.
- Produces: trạm `plan_sales`, `params`: `template`, `price` (chuỗi hiển thị), `ai_label: bool`, `music_dir` (mặc định `resource/songs`). Ghi `output/timeline_v<k>.json` (đã qua `load_timeline` kiểm hợp lệ) và `ctx.data["plan_sales"] = {"timelines": [rel...], "template": id}`.
- Luật lập kế hoạch (logic nghiệp vụ nằm ở đây, không ở bộ dựng):
  - RNG: `random.Random(f"{ctx.job_id}:{k}")` cho phiên bản `k`, nên chạy lại ra giống hệt.
  - Cảnh hook: cảnh có `score` cao nhất (phiên bản k lấy cảnh hạng k nếu có), dài `min(hook.max_seconds, độ dài câu hook)`; chữ style `hook` từ 0 tới hết câu hook.
  - Thân bài: các cảnh còn lại theo `order`; `shuffle` xáo bằng RNG của phiên bản; lặp lại danh sách khi chưa đủ độ dài giọng; cảnh cuối cắt cho khớp độ dài giọng (độ dài video = độ dài `voice_v<k>.wav` + 0,5 s đuôi).
  - Chữ: dòng `caption` của phiên bản k (có `words`); `price` theo `template.price`; `cta` phủ câu CTA; `label` "Video có sử dụng AI" suốt video khi `ai_label`.
  - Nhạc: liệt kê `music_dir` (sắp xếp tên), chọn bằng RNG; khác nhau giữa các phiên bản khi có ≥ 2 bài; không có bài nào thì bỏ nhạc kèm ghi chú.
- [ ] **Step 1: Test đỏ** (dữ liệu `ctx.data` dựng tay, không chạy trạm khác): `test_one_timeline_per_variant_and_valid`; `test_variants_differ_in_hook_music_and_order`; `test_replanning_is_identical`; `test_duration_matches_voice_plus_tail`; `test_plan_fills_duration_with_short_clips` (2 ảnh, giọng 20 s → đủ 20,5 s); `test_ai_label_spans_video`; `test_price_text_placed_by_template`; `test_no_music_dir_gives_note`.
- [ ] **Step 2–4, 5:** đỏ → code → xanh → commit `feat: trạm plan_sales lập Timeline nhiều phiên bản hook`.

#### Task 11.3: Ba mẫu còn lại (Làm: Codex hoặc `lam-theo-mau`, theo mẫu Task 11.1–11.2)

**Files:**
- Create: `config/xvai/mau_dung/so_sanh_truoc_sau.yaml`, `config/xvai/mau_dung/top_3_ly_do.yaml`, `config/xvai/mau_dung/flash_sale.yaml`
- Modify: `app/xvai/stations/plan_sales.py` (ba nhánh `extras`)
- Test: `test/xvai/stations/test_plan_sales_extras.py`

**Interfaces:**
- `split_compare`: cần ít nhất 2 media; cảnh đầu thân bài là `layout="split"` (nửa trên media "trước" = media đầu, nửa dưới = media thứ hai), chữ `title` "TRƯỚC" và "SAU". Chỉ có 1 media → dùng mẫu `hook_can_canh` và ghi chú.
- `numbered`: 3 câu thân bài đầu có chữ `title` "1", "2", "3" ở đầu mỗi câu (theo mốc `tts` của câu đó).
- `countdown`: chữ `title` đếm "3", "2", "1" mỗi số 1 giây trước CTA, và `price` hiện suốt từ sau hook tới hết video.
- [ ] **Step 1: Test đỏ**: `test_split_compare_layout`; `test_split_compare_single_media_falls_back`; `test_numbered_titles_follow_body_timing`; `test_countdown_before_cta`; `test_all_five_templates_render` (`ffmpeg`, 360×640, mỗi mẫu một video, ffprobe đúng khung).
- [ ] **Step 2–4, 5:** đỏ → code → xanh → commit `feat: ba mẫu dựng so sánh, top 3, flash sale`.

---

### T1.12. Công thức `ban_hang_tu_clip`, trạm `export`, CLI, API, nghiệm thu

**Xong khi:** mục 8 đạt đủ.
**Nhìn thấy ở:** `uv run python scripts/xvai/run_recipe.py ban_hang_tu_clip --input …`; `POST /api/v1/xvai/jobs`; thư mục `output/` của job.

#### Task 12.1: Trạm `render` và `export`

**Files:**
- Create: `app/xvai/stations/render.py`, `app/xvai/stations/export.py`
- Test: `test/xvai/stations/test_render_export.py`

**Interfaces:**
- `render`: đọc `ctx.data["plan_sales"]["timelines"]` (hoặc khóa `timelines` của trạm `plan_*` gần nhất), dựng từng bản ra `output/v<k>.mp4` bằng `render_timeline`; ghi `ctx.data["render"] = {"videos": [{"variant": k, "path": rel, "seconds": float, "encoder": str}]}`. Một bản lỗi thì ghi chú và dựng tiếp bản sau; mọi bản lỗi → `StationError`.
- `export`: ảnh bìa `output/v<k>.jpg` (khung ở giây 0,5, `-frames:v 1`); `output/caption.txt` (caption + hashtag); `output/metadata.json` (`recipe`, `template`, mỗi bản: hook, nhạc, độ dài, encoder; `ai_label`); `output/bao_cao.md` (tiếng Việt: các trạm, dự phòng đã dùng, ghi chú, thời gian từng trạm). `params.ai_label=True` thì `metadata.ai_disclosure = "Generated with Xuong Video AI"`.
- [ ] **Step 1: Test đỏ**: `test_render_station_outputs_each_variant` (`ffmpeg`); `test_render_continues_after_one_failure`; `test_export_writes_all_files`; `test_report_lists_fallbacks_in_vietnamese`.
- [ ] **Step 2–4, 5:** đỏ → code → xanh → commit `feat: trạm render và export`.

#### Task 12.2: Công thức, CLI và API

**Files:**
- Create: `recipes/ban_hang_tu_clip.yaml` (theo đề bài dòng 183–206, bỏ bước `compliance` vì là M7 Giai đoạn 2, thêm `transcribe` tắt mặc định, thêm `caption` sau `tts`; `template_style` có đủ 5 mẫu), `scripts/xvai/run_recipe.py`, `app/xvai/api.py`
- Modify: `app/router.py` (thêm một dòng `include_router` cho `app.xvai.api.router`; nếu repo gốc đặt router ở chỗ khác thì sửa đúng chỗ đó, vẫn một dòng)
- Test: `test/xvai/test_recipe_ban_hang.py`, `test/xvai/test_xvai_api.py`

**Interfaces:**
- CLI: `run_recipe.py <recipe_id> --input key=value … --file clips=<đường dẫn> … [--resume <job_dir>]`; in `job_id`, tiến độ từng trạm, đường dẫn `output/`.
- API (chung cơ chế chạy nền `task_manager` của repo gốc):
  - `GET /api/v1/xvai/recipes` → danh sách `{id, title, description}`; `GET /api/v1/xvai/recipes/{id}` → công thức đầy đủ (để Giai đoạn 2 sinh form).
  - `POST /api/v1/xvai/jobs` (multipart: `recipe_id`, `inputs` JSON, file của ô `files`) → `{job_id}`; lỗi ô nhập → 422 kèm `errors` tiếng Việt.
  - `GET /api/v1/xvai/jobs/{job_id}` → nội dung `job.json` (không có đường dẫn tuyệt đối); `job_id` phải là UUID.
  - `POST /api/v1/xvai/jobs/{job_id}/resume`.
  - `GET /api/v1/xvai/jobs/{job_id}/files/{name}` → chỉ file trong `output/`, qua `ctx.resolve`.
- [ ] **Step 1: Test đỏ**: `test_recipe_loads_and_inputs_validate`; `test_recipe_runs_end_to_end_minimal` (`ffmpeg`; không LLM, giọng giả lập, 3 clip mẫu, `variants=3`, `cut_silence=false` → 3 video 1080×1920 có âm thanh và phụ đề, `bao_cao.md` có "mẫu kịch bản"); `test_api_list_and_get_recipe`; `test_api_create_job_validates_inputs`; `test_api_job_id_must_be_uuid`; `test_api_file_download_blocks_traversal` (`name=../job.json` → 404).
- [ ] **Step 2–4, 5:** đỏ → code → xanh → commit `feat: công thức ban_hang_tu_clip, CLI và API`.

#### Task 12.3: Docker và nghiệm thu

**Files:**
- Modify: `compose.yaml` (gắn thư mục `storage/xvai_jobs`, đặt `xvai_render_backend`), `scripts/xvai/smoke_api.py` (thêm chế độ `--recipe ban_hang_tu_clip`), `docs/xvai/lộ-trình.md`
- Test: chạy tay theo mục 8, kết quả dán vào PR.

- [ ] **Step 1:** `docker compose --profile vieneu up -d --build`.
- [ ] **Step 2:** `uv run python scripts/xvai/smoke_api.py --recipe ban_hang_tu_clip --variants 3` → "ĐẠT" cho cả 3 bản.
- [ ] **Step 3:** đo thời gian trạm `render` của bản 30 giây trong `job.json` (mục tiêu < 120 s, giới hạn 4 luồng: `docker compose` đặt `cpus: 4` cho dịch vụ `api` khi đo).
- [ ] **Step 4:** dựng lại một `timeline_v1.json` bằng CLI hai lần, so md5.
- [ ] **Step 5:** Đăng nghe một video, xem 5 mẫu.
- [ ] **Step 6:** cập nhật `lộ-trình.md`, commit `docs: nghiệm thu Giai đoạn 1`.

## 8. Giai đoạn 1 xong khi (tiêu chí của đề bài, viết thành phép kiểm)

| # | Tiêu chí (đề bài) | Phép kiểm | Ở thẻ |
| :--- | :--- | :--- | :--- |
| 1 | Tách điều phối thành trạm độc lập và bộ chạy công thức YAML | Công thức `ban_hang_tu_clip` chạy qua `run_recipe`, `job.json` có trạng thái từng trạm; chạy lại từ trạm lỗi không gọi lại trạm đã xong | T1.2, T1.12 |
| 2 | Chuẩn Timeline JSON có kiểm schema | `timeline.v1.schema.json` khớp model; Timeline sai bị từ chối | T1.1 |
| 3 | Bộ dựng FFmpeg chạy song song MoviePy, chuyển bằng cấu hình | Smoke luồng cũ đạt với cả `moviepy` và `ffmpeg` | T1.4 |
| 4 | Hỗ trợ `h264_nvenc` | Lệnh đúng (test); lùi về `libx264` khi không có GPU (test); chạy thật trên GPU thuê nếu Đăng duyệt (mục 6, dòng 5) | T1.3 |
| 5 | Trạm `ingest`, `silence_cut`, `scenes`, `transcribe`, `script`, `caption` | Test từng trạm xanh, mỗi trạm có test cho nhánh dự phòng | T1.5–T1.10 |
| 6 | 5 mẫu dựng và nhiều phiên bản hook | `test_all_five_templates_render`; smoke ra 3 bản khác hook | T1.11, T1.12 |
| 7 | M1: file và link tải về, chuẩn hóa không lỗi codec | Test ingest; thử tay 1 link TikTok hoặc YouTube của chính Đăng | T1.5 |
| 8 | M2: không LLM vẫn ra kịch bản; JSON hỏng thì sửa hoặc thử lại 1 lần | Test T1.9 | T1.9 |
| 9 | M3: giọng khớp phụ đề, lệch ≤ 0,15 s | `test_end_drift_under_150ms`; Đăng nghe | T1.10 |
| 10 | M4: dấu đủ, không ô vuông, không tràn 1080×1920 | Antigravity cắt khung ở 3 mốc mỗi mẫu, xem dấu và lề | T1.3, T1.12 |
| 11 | M5: video nói 5 phút có 20% im lặng rút ngắn ≥ 15% | Test với mẫu 60 s (cùng tỉ lệ) và một lần chạy tay 5 phút | T1.6 |
| 12 | M6: cùng Timeline dựng hai lần giống hệt; 30 s dưới 2 phút trên CPU 4 nhân | `test_render_is_deterministic`; số đo ở T1.3 và T1.12 | T1.3, T1.12 |
| 13 | Toàn bộ test và lint | `uv run pytest -q test` (số test không giảm so với 4.016 đạt); `ruff` xanh; CI xanh | mọi thẻ |

## 9. Rủi ro

| Rủi ro | Dấu hiệu | Cách đỡ |
| :--- | :--- | :--- |
| Filtergraph quá dài khi nhiều clip (30+ cảnh), FFmpeg chậm hoặc tốn RAM | Dựng 30 s quá 2 phút, RAM > 3 GB | Bộ dựng chia hai bước khi > 20 clip: dựng từng đoạn 10 clip ra file trung gian rồi nối (giữ trong T1.3 nếu đo thấy cần) |
| `-fflags +bitexact` chưa đủ để md5 trùng (libx264 nhiều luồng) | `test_render_is_deterministic` đỏ | Giữ `-threads 4` cố định; nếu vẫn lệch thì đặt `x264-params` `sliced-threads=1`, chấp nhận chậm hơn |
| Mốc từng từ chia theo âm tiết lệch với giọng VieNeu | Antigravity hoặc Đăng thấy chữ chạy trước giọng | Bật `align=whisper` (CPU, model `small`) cho bản thương mại; số liệu lệch ghi vào PR T1.10 |
| `yt-dlp` hỏng với một sàn khi sàn đổi giao diện | Tải link lỗi | Cập nhật `yt-dlp` thường xuyên (ghi vào việc định kỳ); trạm bỏ link hỏng, vẫn chạy với file |
| Nhạc trong `resource/songs/` của repo gốc không rõ giấy phép bán | Kiểm từng bài | Mục 6, dòng 8; trước Giai đoạn 2 thay bằng nhạc có giấy phép rõ |
| Hai luồng (cũ và công thức) cùng sống lâu, sửa một quên một | Lỗi chỉ ở một luồng | Luồng cũ chỉ dùng chung bộ dựng; mọi tính năng mới chỉ làm ở công thức; Giai đoạn 2 chuyển API cũ sang chạy công thức |
