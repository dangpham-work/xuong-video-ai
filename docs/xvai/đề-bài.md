> **Ghi chú của repo (05/12/2026):** đây là đề bài gốc Đăng viết, chép nguyên văn từ bản xuất ngày 05/12/2026.
> - Muốn đổi bài toán thì sửa file này trước, rồi mới sửa code.
> - Luật làm việc của AI lấy theo `AGENTS.md` ở thư mục gốc. Mục "Quy tắc làm việc dành cho AI lập trình" ở cuối file này đã được gộp vào đó. Không nạp cả file này vào mọi phiên vì nó dài khoảng 55 KB.
> - Các chỗ đang chờ Đăng chốt (M10, giấy phép model, đồng ý khi nhân bản giọng và avatar, nhãn AI, câu hỏi còn mở): xem `docs/xvai/bối-cảnh.md`, mục "Chỗ trống Đăng điền".

# Đề bài dự án: Xưởng Video AI bán hàng (fork MoneyPrinterTurbo)

**Ngày cập nhật:** Dec 5, 2026 · **Tác giả:** @Dang Pham

---

## Cách dùng tài liệu này

- Đây là đề bài kỹ thuật chi tiết để giao cho trợ lý AI lập trình (Claude Code, Cursor, Codex…). AI cần đọc hết toàn bộ tài liệu trước khi sửa bất kỳ dòng code nào.
- Fork `MoneyPrinterTurbo` về một repo riêng tư của bạn.
- Xuất tài liệu này ra Markdown và lưu ở thư mục gốc của repo. Đặt tên `CLAUDE.md` nếu dùng Claude Code, `AGENTS.md` nếu dùng Codex hoặc Cursor. Các công cụ này tự động đọc file đó ở mỗi phiên làm việc.
- Mỗi phiên chỉ giao một giai đoạn, hoặc một việc trong mục Lộ trình. Xong việc nào thì đánh dấu hoàn thành việc đó.
- Khi bài toán thay đổi, sửa tài liệu này trước rồi mới yêu cầu AI sửa code.

### Lệnh mở đầu gợi ý cho phiên đầu tiên
> Đọc toàn bộ file CLAUDE.md (hoặc AGENTS.md). Sau đó:
> 1. Tóm tắt lại bài toán trong 5–7 câu để tôi kiểm tra bạn hiểu đúng.
> 2. Khảo sát mã nguồn MoneyPrinterTurbo hiện tại: file nào làm gì, một video đi qua những hàm nào từ lúc nhận yêu cầu đến lúc xuất file.
> 3. Lập kế hoạch chi tiết cho Giai đoạn 0, chia thành các việc nhỏ, mỗi việc làm xong trong tối đa 1 ngày.
> Chưa sửa code cho đến khi tôi đồng ý với kế hoạch. Trả lời bằng tiếng Việt.

---

## Bối cảnh và mục tiêu

Tôi xây dựng một công cụ web tên tạm là **Xưởng Video AI**. Công cụ biến clip thật, ảnh sản phẩm, và mọi nguồn video đầu vào thành nhiều video ngắn định dạng 9:16 bằng tiếng Việt, tối ưu chuyển đổi để đăng TikTok Shop, Shopee Video, Facebook Reels, YouTube Shorts. Nền tảng được phát triển từ bản fork của `MoneyPrinterTurbo`.

### Vấn đề của khách hàng
- Shop nhỏ cần sản xuất số lượng lớn video mỗi ngày nhưng thiếu thời gian và kỹ năng dựng phim. Họ có clip quay thô bằng điện thoại hoặc nguồn video tham khảo nhưng không biết cách biến thành video bán hàng hấp dẫn.
- Các công cụ "dán link ra video" phổ thông làm video chung chung, giọng đọc tiếng Việt chưa tự nhiên, thiếu cấu trúc kịch bản chốt đơn (Hook - Body - CTA) và không tối ưu bộ lọc từ khóa theo chính sách hiển thị của sàn thương mại điện tử.

### Sản phẩm phải làm được
1. Từ clip thật và thông tin sản phẩm, tạo hàng loạt phiên bản video bán hàng có giọng Việt tự nhiên, phụ đề chạy chữ karaoke, khung giá động, lời kêu gọi mua hàng (CTA).
2. Cắt livestream hoặc video dài thành nhiều clip ngắn 15–60 giây bắt đúng các đoạn cao trào chốt đơn.
3. Tự động edit video nói chuyện (Talking Head): cắt bỏ khoảng lặng, zoom nhịp điệu, thêm phụ đề, tự động chuyển khung dọc bám theo khuôn mặt.
4. Bản địa hóa và làm mới (remix) video đa nền tảng: tải video gốc, xóa phụ đề cứng/logo cũ, dịch kịch bản mượt mà, lồng tiếng Việt khớp thời lượng (hoặc nhân bản giọng nói), chèn phụ đề Việt mới.
5. Từ ảnh sản phẩm tĩnh, tách nền sắc nét, ghép phông studio và tạo cảnh chuyển động sống động bằng AI.
6. Tạo nhân vật ảo / Avatar dẫn chuyện khớp khẩu hình (lip-sync) tự nhiên với giọng đọc tiếng Việt.
7. Với mọi video: tự động soát từ khóa dễ bị bóp tương tác trên sàn, hỗ trợ bật/tắt nhãn AI linh hoạt theo nhu cầu người dùng.

### Cách kiếm tiền
- Bán **credit** theo video cho shop nhỏ (video dùng GPU nặng hoặc cảnh tạo sinh AI sẽ tiêu hao nhiều credit hơn do chi phí API/tài nguyên cao hơn).
- **Gói thuê bao theo tháng** cho Agency, KOC, Affiliate làm video số lượng lớn cho nhiều shop/kênh.
- **Dịch vụ làm hộ (Done-for-you)** trong giai đoạn đầu để thu thập dữ liệu thực tế xem mẫu video nào ra đơn tốt nhất.
- **Lợi thế cạnh tranh cốt lõi:** Giọng tiếng Việt tự nhiên đa vùng miền, quy trình kịch bản bán hàng chuẩn chuyển đổi, tốc độ dựng siêu nhanh bằng FFmpeg thuần, và khả năng xử lý đa nguồn dữ liệu tự động hóa hoàn toàn.

---

## Người dùng và 6 tình huống sử dụng

Có ba nhóm người dùng. Mọi màn hình và thông báo đều bằng tiếng Việt, giao diện tối giản, trực quan, thao tác tốt trên cả máy tính lẫn điện thoại.

| Người dùng | Họ là ai | Cần gì nhất |
| :--- | :--- | :--- |
| **Chủ shop nhỏ** | 1–3 người, tự quay bằng điện thoại, ít kỹ năng dựng | Tải clip/ảnh lên hoặc dán link, điền vài ô thông tin cơ bản, nhận video đăng được ngay. |
| **Agency / KOC / Affiliate** | Làm video số lượng lớn cho nhiều shop, nhiều kênh | Nhiều không gian làm việc (workspace), chạy hàng loạt (batch), nhân bản giọng/avatar mẫu, lưu mẫu riêng. |
| **Quản trị viên (tôi)** | Vận hành toàn bộ hệ thống | Xem job lỗi, theo dõi chi phí API/GPU theo từng khách để tối ưu biên lợi nhuận, quản lý gói cước & tài khoản. |

### Sáu tình huống chính (Mỗi tình huống là một "Công thức")

1. **Video bán hàng từ clip thật (`ban_hang_tu_clip`)**
   - *Đầu vào:* 1–15 clip hoặc ảnh sản phẩm, tên sản phẩm, giá, ưu đãi, điểm nổi bật, ngành hàng, độ dài mong muốn.
   - *Đầu ra:* 3–5 phiên bản video 9:16 khác nhau ở câu mở đầu (hook) và thứ tự sắp xếp cảnh, có giọng Việt, phụ đề chạy chữ từng từ, khung giá, lời kêu gọi bấm giỏ hàng, kèm caption và hashtag.
2. **Cắt livestream hoặc video dài thành clip (`cat_livestream`)**
   - *Đầu vào:* File video hoặc dán link livestream/video dài (TikTok, Douyin, YouTube, Facebook, Shopee...).
   - *Đầu ra:* 3–15 clip dài 15–60 giây, tự động chọn đoạn có thông tin bán hàng/cao trào, khung dọc tự động bám theo người nói, cắt khoảng lặng, phụ đề theo từng từ, tiêu đề giật tít 3 giây đầu.
3. **Tự động edit video nói chuyện (`edit_noi_chuyen`)**
   - *Đầu vào:* Một video quay trực diện trước camera.
   - *Đầu ra:* Video đã cắt sạch khoảng lặng/từ thừa, hiệu ứng zoom nhịp điệu (punch-in/out), có phụ đề, chuyển khung dọc 9:16, kèm thống kê số giây đã cắt gọn.
4. **Bản địa hóa & Làm mới video đa nền tảng (`ban_dia_hoa_video`)**
   - *Đầu vào:* File video hoặc dán link bất kỳ (Douyin, TikTok, Reels, Shorts...).
   - *Đầu ra:* Video chất lượng cao đã xóa phụ đề cứng/logo cũ, dịch kịch bản sang tiếng Việt tự nhiên, lồng tiếng Việt khớp thời lượng (hoặc dùng giọng nhân bản), có phụ đề Việt mới và bộ lọc tối ưu phân phối (tránh trùng lặp thuật toán).
5. **Video quảng cáo từ ảnh sản phẩm (`anh_thanh_video`)**
   - *Đầu vào:* 1–5 ảnh sản phẩm và thông tin bán hàng.
   - *Đầu ra:* Video có ảnh đã tách nền sắc nét trên phông studio ánh sáng chuẩn, kết hợp cảnh chuyển động AI sống động (tùy chọn), giọng đọc và phụ đề như tình huống 1.
6. **Video nhân vật ảo / Avatar dẫn chuyện (`avatar_ban_hang`)**
   - *Đầu vào:* Ảnh chân dung hoặc video mẫu của KOC/chủ shop + thông tin sản phẩm + giọng mẫu (hoặc chọn giọng TTS).
   - *Đầu ra:* Video nhân vật nói chuyện khớp khẩu hình (lip-sync) tự nhiên với lời thoại tiếng Việt, xen kẽ các cảnh cận sản phẩm.

---

## Repo gốc MoneyPrinterTurbo: Giữ, Thay, Thêm

Dự án fork từ `MoneyPrinterTurbo` (bản 1.3.9). Repo gốc đã có sẵn quy trình cơ bản: chủ đề $\rightarrow$ kịch bản $\rightarrow$ giọng $\rightarrow$ cảnh $\rightarrow$ phụ đề $\rightarrow$ nhạc, giao diện Streamlit, REST API FastAPI, hàng đợi bộ nhớ hoặc Redis, Docker. Tuy nhiên, repo gốc chưa có khái niệm người dùng/workspace, bộ dựng dùng MoviePy khá chậm và tốn RAM, file điều phối dài hơn 1.500 dòng, file ghép video dài hơn 1.400 dòng.

### Giữ lại
- Lớp API FastAPI, cơ chế xác thực API, hàng đợi Redis và cơ chế khôi phục hàng đợi khi khởi động lại.
- Các bộ kết nối (adapter) nhà cung cấp LLM và giọng đọc.
- Logic tính toán căn thời gian, ngắt dòng phụ đề cơ bản, hệ thống quản lý cấu hình (`config.toml`), cấu trúc Docker.

### Thay thế
- **Giao diện Streamlit $\rightarrow$ Web app thật:** Xây dựng giao diện web hiện đại (Next.js/React) thân thiện với điện thoại. Streamlit chỉ giữ lại làm công cụ nội bộ để kỹ thuật viên test nhanh.
- **Bộ dựng MoviePy $\rightarrow$ Bộ dựng FFmpeg đọc Timeline JSON:** Viết bộ dựng mới chạy song song với bộ cũ, chuyển đổi linh hoạt bằng một công tắc cấu hình. Chỉ gỡ bỏ hoàn toàn MoviePy khi bộ dựng FFmpeg mới đã chạy ổn định qua mọi bài kiểm thử (nhanh hơn 5–10 lần, hỗ trợ tăng tốc phần cứng GPU NVENC).
- **Nguồn cảnh mặc định (Pexels/Pixabay) $\rightarrow$ Đa nguồn linh hoạt:** Ưu tiên clip/ảnh thật của shop tải lên hoặc tải qua link là nguồn chính; thư viện video stock chỉ dùng làm B-roll chèn lấp chỗ trống khi thiếu cảnh.
- **Giọng đọc Edge TTS $\rightarrow$ Hệ sinh thái TTS chất lượng cao:** Tích hợp **VieNeu-TTS v3 Turbo** (chạy máy chủ chuẩn OpenAI `/v1/audio/speech`), **F5-TTS / viXTTS** (nhân bản giọng nói), **FPT.AI TTS**, **ElevenLabs**, **OpenAI TTS**. Vẫn giữ Edge TTS làm phương án dự phòng miễn phí khi chạy thử nghiệm.
- **Thương hiệu:** Đổi tên sản phẩm thành **Xưởng Video AI**, xóa toàn bộ link quảng cáo và affiliate cũ trong README và giao diện.

### Thêm mới
- **Tách file điều phối thành các Trạm độc lập, nối bằng Công thức YAML:** Đây là thay đổi kiến trúc quan trọng nhất của dự án.
- **Chép lời tiếng Việt độ chính xác cao:** Tích hợp `faster-whisper` (large-v3) và `PhoWhisper` để lấy mốc thời gian chính xác đến từng từ (word-level timestamps).
- **Tích hợp toàn diện các repo AI nguồn mở tốt nhất hiện nay** (không giới hạn bởi rào cản giấy phép, chạy qua cơ chế bọc trạm độc lập hoặc microservice):
  - `yt-dlp`: Tải video/livestream đa nền tảng chất lượng gốc, tự động bỏ watermark.
  - `auto-editor`: Cắt khoảng lặng thông minh theo âm thanh và chuyển động.
  - `PySceneDetect` + `OpenShorts` + `YOLOv8` / `MediaPipe`: Tách cảnh, chấm điểm đoạn highlight hay nhất, và cắt khung dọc bám theo khuôn mặt/vật thể.
  - `VideoLingo` & `OpenCreator/KrillinAI` / `pyVideoTrans`: Quy trình dịch thuật theo ngữ cảnh, tách nhạc nền/giọng nói (`Demucs` / `UVR5`), lồng tiếng khớp khẩu hình.
  - `video-subtitle-remover` & `ProPainter`: Xóa phụ đề cứng, xóa logo/vật thể thừa trên video mượt mà.
  - `BiRefNet` & `RMBG-2.0`: Tách nền ảnh sản phẩm tốc độ cao, giữ chi tiết cạnh/tóc sắc nét.
  - `Wan2.2`, `FLUX`, `fal.ai` (Kling, Hailuo, Runway): Tạo phông nền studio và biến ảnh tĩnh thành cảnh chuyển động video AI.
  - `MuseTalk` & `LatentSync`: Khớp khẩu hình (lip-sync) cho nhân vật ảo/avatar nói tiếng Việt.
- **Hệ thống SaaS hoàn chỉnh:** Tài khoản, không gian riêng từng shop (workspace), ví credit, thanh toán tự động, trang quản trị, cơ sở dữ liệu Postgres, lưu trữ kiểu S3 (MinIO / Cloudflare R2 / AWS S3).

---

## Kiến trúc mục tiêu

Mọi loại video đều đi chung một đường ống thống nhất: **Công thức (YAML)** gọi lần lượt **các Trạm (Stations)** $\rightarrow$ các trạm đọc và ghi dữ liệu chung vào **Hồ sơ job (`job_context`)** $\rightarrow$ trạm lập kế hoạch tạo ra **Timeline JSON** $\rightarrow$ **Bộ dựng FFmpeg** đọc Timeline JSON và xuất ra file MP4 hoàn chỉnh. Bộ dựng không tự quyết định logic nghiệp vụ nào, nhờ đó việc thêm hoặc thay đổi trạm sẽ không bao giờ làm hỏng khâu dựng phim.

```
[Web App (Next.js/React)] 
       │
       ▼
[API (FastAPI)] ──(Xác thực, kiểm tra credit, tạo job)──► [Hàng đợi Redis]
                                                                 │
                     ┌───────────────────────────────────────────┤
                     ▼                                           ▼
        [Worker CPU (Chạy thường trực)]             [Worker GPU (Thuê theo giờ/Tự bật tắt)]
         ├─ Đọc Công thức (file YAML)                ├─ Chép lời (Whisper large-v3 / PhoWhisper)
         ├─ Chạy các trạm nhẹ & gọi API ngoài        ├─ Giọng đọc tự host (VieNeu / F5-TTS)
         ├─ Lập Timeline JSON                        ├─ Tách nền (RMBG-2.0 / BiRefNet)
         └─ Bộ dựng FFmpeg (libx264)                 ├─ Xóa phụ đề/logo (ProPainter)
                     │                               ├─ Tạo video & Lip-sync (Wan2.2 / MuseTalk)
                     │                               └─ Bộ dựng FFmpeg tăng tốc GPU (h264_nvenc)
                     └───────────────────┬───────────────────────┘
                                         ▼
              [Postgres] <─── [Lưu trữ S3 (MinIO/R2)] ───> [Dịch vụ ngoài: LLM, FPT.AI, fal.ai]
```

### Các thành phần hệ thống
- **Web app:** Chọn công thức, tự động sinh biểu mẫu nhập liệu từ YAML, tải file/dán link, theo dõi tiến độ từng trạm theo thời gian thực, xem trước và tải video.
- **API:** FastAPI mở rộng từ MoneyPrinterTurbo. Xác thực người dùng, kiểm tra số dư credit, tạo job, quản lý webhook thanh toán, trả trạng thái.
- **Hàng đợi Redis:** Điều phối hàng đợi ưu tiên, giới hạn số job chạy đồng thời theo từng shop và toàn hệ thống.
- **Worker CPU:** Chạy công thức, các trạm xử lý logic/gọi API cloud và bộ dựng FFmpeg.
- **Worker GPU (tự động co giãn):** Xử lý các trạm AI nặng tại chỗ (chép lời, giọng tự host, tách nền, xóa phụ đề, Wan2.2, MuseTalk). Tự động bật khi hàng đợi có việc nặng và tắt khi rảnh để tối ưu chi phí.
- **Postgres:** Lưu thông tin người dùng, shop, workspace, lịch sử job, biến động credit, báo cáo chi phí.
- **Kho lưu trữ kiểu S3:** Lưu file gốc, file trung gian giữa các trạm, và video xuất thành phẩm. File trung gian tự động dọn dẹp sau 7 ngày.
- **Dịch vụ ngoài:** LLM (OpenAI, Claude, Gemini, DeepSeek), TTS cloud (FPT.AI, ElevenLabs), Video AI cloud (fal.ai).

### Trạm (Station)
Là một module/hàm độc lập nhận vào `job_context` cùng tham số cấu hình, đọc dữ liệu đầu vào và ghi kết quả đầu ra vào `job_context`. Mỗi trạm đều có **phương án dự phòng (fallback)** khi thiếu thư viện hoặc thiếu GPU/API (ví dụ: không có GPU chạy Whisper thì gọi API chép lời; không có `auto-editor` thì dùng bộ lọc `silencedetect` của FFmpeg).

Danh sách các trạm tiêu chuẩn:
1. `ingest`: Nhập nguồn (tải file lên, chuẩn hóa codec, tải video/livestream qua `yt-dlp`).
2. `silence_cut`: Cắt bỏ khoảng lặng và tiếng thở thừa (`auto-editor` / FFmpeg).
3. `scenes`: Tách cảnh tự động (`PySceneDetect`), nhận diện vật thể/khuôn mặt (`YOLOv8` / `MediaPipe`).
4. `reframe`: Cắt khung dọc 9:16 thông minh bám theo khuôn mặt người nói hoặc tâm điểm chuyển động.
5. `transcribe`: Chép lời tiếng Việt xuất mốc thời gian từng từ (`faster-whisper` / `PhoWhisper`).
6. `script`: Viết kịch bản bán hàng đa phiên bản hook (`LLM` / mẫu có sẵn).
7. `compliance`: Soát và tối ưu từ khóa tránh bóp tương tác trên sàn TMĐT.
8. `tts`: Tạo giọng đọc hoặc nhân bản giọng nói từng câu (`VieNeu-TTS`, `F5-TTS`, `FPT.AI`, `ElevenLabs`, `Edge TTS`).
9. `demucs`: Tách tách riêng giọng nói gốc và nhạc nền/tiếng động hiện trường (`Demucs` / `UVR5`).
10. `subtitle_remove`: Xóa phụ đề cứng và logo cũ trên video (`video-subtitle-remover` / `ProPainter`).
11. `translate`: Dịch kịch bản giữ nguyên sắc thái bán hàng và căn chỉnh độ dài câu khớp thời gian gốc.
12. `dubbing`: Lồng tiếng Việt khớp thời lượng (co giãn tốc độ thông minh).
13. `highlights`: Chấm điểm và trích xuất các đoạn bán hàng đắt giá nhất từ livestream/video dài.
14. `remove_bg`: Tách nền ảnh sản phẩm (`RMBG-2.0` / `BiRefNet`) và ghép phông studio.
15. `ai_video`: Tạo cảnh chuyển động AI từ ảnh (`Wan2.2` / `fal.ai`).
16. `lipsync`: Khớp khẩu hình nhân vật ảo (`MuseTalk` / `LatentSync`).
17. `plan_*`: Các trạm lập kế hoạch dựng (`plan_sales`, `plan_livestream`, `plan_talking`, `plan_localize`, `plan_photo`, `plan_avatar`) xuất ra `Timeline JSON`.
18. `render`: Bộ dựng FFmpeg đọc `Timeline JSON` và xuất MP4.
19. `export`: Xuất file thành phẩm, ảnh bìa (thumbnail), caption, hashtag, báo cáo chi tiết và đẩy lên S3.
20. `cli_runner`: Trạm vạn năng cho phép gọi bất kỳ công cụ/repo AI nào thông qua dòng lệnh hoặc REST API nội bộ trong môi trường Python/container riêng biệt để tránh xung đột thư viện.

### Công thức (Recipe YAML)
Một file YAML định nghĩa hoàn chỉnh một loại video: mã định danh, tiêu đề, danh sách ô nhập liệu (Web app tự động sinh giao diện biểu mẫu từ đây), và danh sách các bước chạy (tên trạm, tham số, điều kiện chạy `when`).

Ví dụ cấu trúc file `recipes/ban_hang_tu_clip.yaml`:
```yaml
id: ban_hang_tu_clip
title: Video bán hàng từ clip thật
description: Biến clip quay thô và ảnh sản phẩm thành nhiều phiên bản video 9:16 chuẩn chốt đơn
inputs:
  - {key: clips, label: "Clip hoặc ảnh sản phẩm", type: files, required: true}
  - {key: video_links, label: "Link video tham khảo/nguồn (tuỳ chọn)", type: textarea, required: false}
  - {key: product_name, label: "Tên sản phẩm", type: text, required: true}
  - {key: price, label: "Giá bán & Khuyến mãi", type: text, required: false}
  - {key: highlights, label: "Điểm nổi bật của sản phẩm", type: textarea, required: true}
  - {key: template_style, label: "Phong cách dựng", type: select, options: ["hook_can_canh", "review_chan_that", "so_sanh_truoc_sau"], default: "hook_can_canh"}
  - {key: variants, label: "Số phiên bản Hook muốn tạo", type: number, default: 3, min: 1, max: 5}
  - {key: cut_silence, label: "Tự động cắt khoảng lặng", type: checkbox, default: true}
  - {key: ai_label, label: "Gắn nhãn Video có sử dụng AI", type: checkbox, default: false}
steps:
  - {use: ingest, with: {files: "${inputs.clips}", links: "${inputs.video_links}"}}
  - {use: silence_cut, when: "${inputs.cut_silence}"}
  - {use: scenes, with: {max_shot: 3.5}}
  - {use: script, with: {product: "${inputs.product_name}", price: "${inputs.price}", highlights: "${inputs.highlights}", variants: "${inputs.variants}"}}
  - {use: compliance, with: {mode: "auto_replace"}}
  - {use: tts, with: {source: "script"}}
  - {use: plan_sales, with: {template: "${inputs.template_style}"}}
  - {use: render}
  - {use: export, with: {ai_label: "${inputs.ai_label}"}}
```

### Timeline JSON
Đây là bản hợp đồng dữ liệu chặt chẽ giữa các trạm lập kế hoạch và bộ dựng FFmpeg. Định dạng luôn được kiểm tra tính hợp lệ (JSON Schema validation) trước khi đưa vào dựng:

```json
{
  "canvas": {"width": 1080, "height": 1920, "fps": 30},
  "clips": [
    {
      "src": "clip1.mp4",
      "in": 2.0,
      "out": 4.8,
      "fit": "cover",
      "crop_x": 0.5,
      "zoom": 0.04,
      "transition": "fade"
    }
  ],
  "audio": {
    "source_volume": 0.12,
    "voice": "voice_full.wav",
    "music": "bg_music.mp3",
    "music_volume": 0.15,
    "auto_ducking": true
  },
  "texts": [
    {"text": "Đừng mua khi chưa xem hết video này!", "start": 0.0, "end": 2.6, "style": "hook"},
    {
      "text": "Đây là dòng sản phẩm bán chạy nhất",
      "start": 2.6,
      "end": 5.2,
      "style": "caption",
      "words": [
        {"w": "Đây", "start": 2.6, "end": 2.9},
        {"w": "là", "start": 2.9, "end": 3.1},
        {"w": "dòng", "start": 3.1, "end": 3.4}
      ]
    },
    {"text": "199.000đ - Freeship", "start": 9.0, "end": 12.0, "style": "price"},
    {"text": "Bấm giỏ hàng góc trái ngay!", "start": 12.0, "end": 14.5, "style": "cta"},
    {"text": "Video có sử dụng AI", "start": 0.0, "end": 14.5, "style": "label"}
  ],
  "metadata": {
    "ai_disclosure": "Generated with Xuong Video AI",
    "template": "hook_can_canh"
  }
}
```
- **Chế độ khung hình (`fit`):** `cover` (lấp đầy khung dọc), `blur` (giữ nguyên tỷ lệ gốc, làm mờ nền trên dưới – tối ưu cho ảnh và clip ngang), `crop` (cắt khung dọc theo tọa độ khuôn mặt `crop_x` từ 0.0 đến 1.0).
- **Kiểu chữ (`style`):** `hook` (tiêu đề giật tít đầu video), `title` (tiêu đề phụ), `caption` (chạy chữ karaoke đổi màu theo từng từ), `price` (thẻ giá động nổi bật), `cta` (nút kêu gọi hành động), `label` (nhãn AI tùy chọn).

### Bộ dựng FFmpeg
- Thực thi tối ưu hóa bằng chuỗi lệnh FFmpeg (complex filtergraph) cho mỗi video.
- **Thứ tự xử lý:** Cắt đoạn (`trim`) $\rightarrow$ co giãn & cắt khung (`scale/crop/pad`) $\rightarrow$ hiệu ứng chuyển động nhẹ (`zoompan`) $\rightarrow$ nối cảnh (`concat/xfade`) $\rightarrow$ chèn phụ đề nghệ thuật ASS (`libass`) $\rightarrow$ trộn âm thanh gốc, giọng đọc và nhạc nền (tự động nén âm lượng nhạc nền `sidechaincompress` khi có giọng đọc) $\rightarrow$ chuẩn hóa âm lượng chuẩn mạng xã hội `-14 LUFS` (`loudnorm`) $\rightarrow$ xuất file MP4 H.264/AAC.
- Luôn lưu kèm file `timeline.json` và file phụ đề `subtitles.ass` bên cạnh video thành phẩm để dễ dàng kiểm tra hoặc chỉnh sửa lại nhanh chóng mà không cần chạy lại AI từ đầu.
- Bộ mã hóa video tự động nhận diện phần cứng hoặc chọn trong cấu hình: dùng `h264_nvenc` khi chạy trên Worker GPU để xuất video siêu tốc, và `libx264` (preset `fast`/`medium`) khi chạy trên Worker CPU.

### Hồ sơ Job (Job Context)
Mỗi job có một thư mục làm việc riêng biệt (đồng bộ với S3), chứa đầy đủ:
- `job.json`: Trạng thái hiện tại, tiến độ từng trạm, thời gian chạy, chi phí API/GPU phát sinh, nhật ký lỗi chi tiết.
- `timeline.json` & `subtitles.ass`: Dữ liệu dựng phim.
- `workspace_temp/`: Các file trung gian (audio từng câu, clip đã cắt khoảng lặng, ảnh đã tách nền).
- `output/`: Thư mục thành phẩm gồm các phiên bản video `.mp4`, ảnh bìa `.jpg`, `caption.txt`, `metadata.json`, `bao_cao.md`.

---

## Yêu cầu chức năng theo module

Mỗi module ghi rõ việc phải làm và tiêu chí nghiệm thu. Chỉ coi một module là hoàn thành khi đạt đủ mọi tiêu chí.

### M1. Nhập nguồn đa năng (Ingest)
- Nhận đa dạng file tải lên (`mp4, mov, webm, mkv, avi, jpg, png, webp`) và danh sách link video/livestream (TikTok, Douyin, Shopee, YouTube, Facebook, Instagram).
- Link được tải tự động qua `yt-dlp` với cấu hình lấy chất lượng video và âm thanh cao nhất, tự động loại bỏ watermark nếu nền tảng hỗ trợ.
- Tự động chuẩn hóa thông số đầu vào (kiểm tra lỗi file, đọc độ phân giải, FPS, thời lượng, trích xuất thông tin luồng âm thanh) và lưu vào hồ sơ job.
- **Nghiệm thu:** Tải lên file nặng hoặc dán link từ các nền tảng phổ biến đều tải về thành công, chuẩn hóa định dạng mượt mà để các trạm sau xử lý không bị lỗi codec.

### M2. Kịch bản bán hàng thông minh (Script)
- LLM (hỗ trợ OpenAI, Claude, Gemini, DeepSeek, hoặc Ollama tự host) viết kịch bản từ thông tin sản phẩm: $N$ câu hook dưới 70 ký tự, 3–6 câu thân bài (đánh vào nỗi đau $\rightarrow$ giải pháp $\rightarrow$ bằng chứng/ưu đãi), 1 câu kêu gọi mua hàng (CTA), caption dưới 150 ký tự, 3–5 hashtag xu hướng. Kết quả trả về định dạng JSON chuẩn.
- Tự động tính toán độ dài lời đọc khớp với thời lượng video mục tiêu (trung bình ~15 ký tự/giây đối với tiếng Việt).
- Nếu không cấu hình LLM hoặc API gặp sự cố, hệ thống tự động chuyển sang bộ thư viện mẫu kịch bản tiếng Việt theo ngành hàng có sẵn.
- **Nghiệm thu:** Không có LLM vẫn sinh được kịch bản hoàn chỉnh; nếu LLM trả về JSON sai cú pháp thì hệ thống tự động sửa lỗi (JSON repair) hoặc thử lại 1 lần trước khi dùng mẫu dự phòng.

### M3. Giọng đọc & Nhân bản giọng nói (TTS & Voice Cloning)
- Hỗ trợ đa dạng nguồn giọng đọc:
  - Máy chủ tự host chuẩn OpenAI: **VieNeu-TTS v3 Turbo** (giọng đọc tiếng Việt tự nhiên tốc độ cao).
  - Nhân bản giọng nói (Voice Cloning): **F5-TTS / viXTTS** (tạo giọng đọc giống hệt giọng mẫu của chủ shop/KOC chỉ từ một đoạn ghi âm 5–10 giây).
  - Dịch vụ Cloud chất lượng cao: **FPT.AI TTS**, **ElevenLabs**, **OpenAI TTS**.
  - Phương án dự phòng miễn phí: **Edge TTS** và chế độ "không giọng" (dựng thử bằng khoảng lặng đúng độ dài).
- Đọc từng câu kịch bản thành từng file audio riêng lẻ để đo chính xác thời lượng từng câu đến từng mili-giây, sau đó mới ghép nối và xếp lên timeline.
- **Nghiệm thu:** Video 30 giây có giọng đọc khớp khít với phụ đề và chuyển cảnh, độ lệch không quá 0,15 giây.

### M4. Phụ đề động chuẩn TikTok (Captions)
- Nếu có mốc thời gian từng từ (từ máy chép lời Whisper): dùng trực tiếp mốc thời gian đó. Nếu không có (từ giọng đọc TTS): tự động căn chỉnh (forced alignment) hoặc chia thời gian theo tỷ lệ độ dài âm tiết.
- Mỗi dòng hiển thị tối đa 4–5 từ hoặc 26 ký tự. Từ đang đọc đổi màu nổi bật (hiệu ứng karaoke, mặc định vàng/xanh neon trên nền chữ trắng viền đen đổ bóng). Tự động highlight/phóng to các từ khóa chốt đơn (giá tiền, giảm giá, freeship).
- Vị trí phụ đề tự động nằm gọn trong vùng an toàn (Safe Zone) phía trên cụm nút tương tác và mô tả của TikTok/Reels/Shopee.
- **Nghiệm thu:** Dấu tiếng Việt hiển thị đầy đủ, sắc nét, không lỗi font/ô vuông; chữ không bao giờ tràn khỏi khung 1080×1920 hoặc bị che bởi giao diện ứng dụng.

### M5. Cắt khoảng lặng, Chọn cảnh & Auto-Reframe
- **Cắt khoảng lặng:** Dùng `auto-editor` (nếu đã cài) hoặc bộ lọc `silencedetect` của FFmpeg để cắt sạch các đoạn im lặng, ngập ngừng, lấy hơi dư thừa. Ngưỡng âm thanh (dB) và khoảng lề (margin) cấu hình được.
- **Tách cảnh & Nhận diện thông minh:** Tách cảnh tự động bằng `PySceneDetect` (dự phòng bằng FFmpeg). Dùng `YOLOv8` / `MediaPipe` để nhận diện khuôn mặt, sản phẩm và chuyển động. Mỗi cảnh trong video bán hàng được cắt nhịp nhanh (tối đa 2,5–3,5 giây).
- **Cắt khung dọc tự động (Auto-Reframe):** Chuyển đổi video ngang (16:9) sang dọc (9:16) bằng cách bám mượt mà theo tọa độ khuôn mặt người nói; nếu không có mặt thì bám theo vùng chuyển động chính, sau cùng mới lấy tâm khung hình.
- **Nghiệm thu:** Video nói chuyện dài 5 phút có 20% thời gian im lặng được tự động rút gọn đi ít nhất 15–20%, nhịp nói liền mạch, không cắt lẹm vào giữa từ.

### M6. Bộ dựng FFmpeg & Mẫu video bán hàng
- Đọc `Timeline JSON`, kiểm tra hợp lệ bằng schema, xuất MP4 chuẩn 9:16 (1080×1920, 30/60 fps), có tùy chọn giữ nguyên tỷ lệ khung hình gốc nếu cần.
- Tích hợp sẵn ít nhất **5 mẫu dựng bán hàng** chuyên nghiệp:
  1. *Hook 3 giây giật tít + Cận cảnh sản phẩm + Khung giá động + CTA.*
  2. *Review chân thật / Kể chuyện trải nghiệm thực tế.*
  3. *So sánh Trước / Sau (chia đôi màn hình hoặc hiệu ứng gạt).*
  4. *Top 3 lý do nên sở hữu sản phẩm (đánh số thứ tự động).*
  5. *Flash Sale / Đếm ngược khuyến mãi sốc.*
- Tự động tạo nhiều phiên bản (A/B testing) từ một lần nhập liệu: mỗi phiên bản dùng một câu hook khác nhau, đổi nhạc nền và xáo trộn thứ tự các cảnh B-roll.
- **Nghiệm thu:** Cùng một `Timeline JSON` dựng hai lần ra kết quả giống hệt nhau; video 30 giây dựng xong dưới 30 giây trên GPU (NVENC) hoặc dưới 2 phút trên CPU 4 nhân.

### M7. Bộ lọc tối ưu từ khóa sàn TMĐT (Content Guard)
- Bộ quy tắc từ khóa đặt trong file cấu hình YAML (`config/compliance_rules.yaml`), cho phép cập nhật dễ dàng mà không cần sửa code.
- Phân loại các nhóm từ khóa dễ bị TikTok Shop / Shopee quét vi phạm hoặc bóp tương tác: từ khẳng định tuyệt đối ("tốt nhất", "số 1", "100%", "vĩnh viễn"); từ mang tính điều trị y tế ("chữa khỏi", "điều trị dứt điểm"); từ điều hướng ra ngoài sàn ("Zalo", "số điện thoại", "inbox riêng").
- Hỗ trợ 2 chế độ xử lý: **Tự động thay thế** bằng từ đồng nghĩa an toàn (ví dụ: "chữa khỏi" $\rightarrow$ "hỗ trợ cải thiện", "100%" $\rightarrow$ "cực kỳ hiệu quả") hoặc **Cảnh báo** kèm chấm điểm độ an toàn từ 0–100 để người dùng tự chỉnh sửa.
- **Nghiệm thu:** Kịch bản chứa từ khóa nhạy cảm được phát hiện chính xác và tự động thay thế mượt mà mà không làm thay đổi ngữ nghĩa tự nhiên của câu.

### M8. Nhãn AI tùy chọn & Báo cáo xuất file
- Tùy chọn bật/tắt nhãn `"Video có sử dụng AI"` hiển thị tinh tế ở góc trên bên phải video và ghi vào metadata của file theo lựa chọn của người dùng trên giao diện.
- Mỗi job xuất ra đầy đủ bộ tài nguyên trong thư mục `output/`: video thành phẩm `.mp4`, ảnh bìa `.jpg`, `caption.txt` (kèm hashtag tối ưu), `metadata.json`, và `bao_cao.md` (tóm tắt thông số kỹ thuật, thời gian xử lý từng trạm, chi phí tài nguyên, kết quả tối ưu từ khóa).
- **Nghiệm thu:** Bật tùy chọn thì video có nhãn AI rõ ràng; tắt tùy chọn thì video sạch hoàn toàn không có nhãn; đầy đủ file báo cáo và caption đi kèm.

### M9. Cắt livestream & Video dài thành clip ngắn (Long-to-Short)
- Chép lời toàn bộ livestream/video dài bằng `faster-whisper` (large-v3).
- Dùng LLM (kết hợp phân tích cao trào âm thanh và mật độ từ khóa chốt đơn như *giá, giảm, freeship, tặng, combo, voucher, chốt đơn*) để tự động trích xuất 3–15 phân đoạn hấp dẫn nhất dài 15–60 giây.
- Tự động đóng gói từng phân đoạn thành video 9:16 hoàn chỉnh: auto-reframe bám mặt người nói, cắt khoảng lặng bên trong, chèn phụ đề chạy chữ từng từ, và thêm thanh tiêu đề thu hút (headline banner) ở 3 giây đầu tiên.
- **Nghiệm thu:** Livestream 1 giờ được xử lý và xuất ra các clip ngắn trong vòng 10–15 phút khi có GPU; các clip trích xuất có nội dung trọn vẹn, không chồng chéo nhau.

### M10. Bản địa hóa & Làm mới video đa nền tảng (Localization & Remix)
- Tách riêng giọng nói gốc và giữ lại nhạc nền/hiệu ứng âm thanh gốc bằng `Demucs` / `UVR5`.
- Xóa phụ đề cứng và logo/watermark cũ trên khung hình bằng `video-subtitle-remover` / `ProPainter`.
- Chép lời video gốc $\rightarrow$ LLM dịch sang tiếng Việt tự nhiên theo văn phong bán hàng (giữ đúng cấu trúc câu và độ dài ngắn gọn để đọc kịp trong thời lượng cảnh gốc) $\rightarrow$ Đọc giọng tiếng Việt từng câu (hoặc dùng giọng nhân bản) $\rightarrow$ Tự động khớp thời gian (co giãn tốc độ đọc tối đa 1,35x) $\rightarrow$ Trộn với âm thanh nền gốc $\rightarrow$ Chèn phụ đề tiếng Việt mới.
- Tích hợp bộ tùy chọn **Remix chống trùng lặp** (tinh chỉnh nhẹ tốc độ 1.02x, lật ngang khung hình thông minh, tinh chỉnh bộ lọc màu, chèn khung viền động) giúp video đạt phân phối tối đa trên các nền tảng.
- **Nghiệm thu:** Video gốc được xóa sạch chữ cũ, lồng tiếng Việt khớp nhịp điệu tự nhiên; nếu có câu dịch nào vẫn hơi dài sau khi tăng tốc 1,35x thì hệ thống tự động rút gọn câu dịch hoặc đánh dấu vào báo cáo.

### M11. Ảnh sản phẩm thành cảnh AI & Avatar dẫn chuyện
- **Tách nền & Ghép Studio:** Tách nền ảnh sản phẩm tốc độ cao bằng `RMBG-2.0` hoặc `BiRefNet`, tự động tạo bóng đổ chân thực và đặt lên phông nền studio chuyên nghiệp (hoặc tạo phông nền theo mô tả bằng `FLUX`).
- **Tạo cảnh chuyển động AI:** Biến ảnh sản phẩm tĩnh thành đoạn video chuyển động 5 giây sống động (xoay góc máy, hiệu ứng ánh sáng, khói/nước chuyển động) thông qua `Wan2.2` (tự host trên GPU) hoặc API `fal.ai` (Kling, Hailuo, Runway).
- **Avatar dẫn chuyện (Lip-sync):** Từ 1 ảnh chân dung hoặc video mẫu của KOC/chủ shop, sử dụng `MuseTalk` hoặc `LatentSync` để tạo video nhân vật nói chuyện khớp khẩu hình hoàn hảo với file giọng đọc tiếng Việt.
- Hiển thị chi phí credit dự kiến trước khi chạy các tác vụ tạo sinh AI nặng.
- **Nghiệm thu:** Khi có GPU/API thì xuất ra cảnh chuyển động AI và nhân vật nhép môi mượt mà; nếu thiếu khóa API hoặc tắt chế độ AI thì hệ thống tự động chuyển sang hiệu ứng chuyển động camera 2.5D (Ken Burns) trên ảnh đã tách nền để đảm bảo vẫn ra video hoàn chỉnh.

### M12. Tài khoản, Workspace, Credit, Thanh toán & Quản trị
- **Phân quyền người dùng:** Đăng ký, đăng nhập bảo mật. Chủ shop sở hữu không gian làm việc (workspace) riêng; tài khoản Agency/KOC quản lý được nhiều workspace của nhiều shop khác nhau và chia sẻ bộ mẫu/giọng đọc chung.
- **Hệ thống Credit thông minh:** Bảng giá credit cấu hình linh hoạt trong file YAML (tính theo độ dài video và các trạm AI nâng cao sử dụng). Tự động trừ credit khi job hoàn thành thành công, hoàn lại 100% credit nếu job gặp lỗi hệ thống.
- **Thanh toán tự động:** Tích hợp nạp credit và gia hạn gói tháng tự động qua chuyển khoản ngân hàng **VietQR** (kết nối Sepay / Casso webhook xác nhận trong 5 giây) và sẵn sàng mở rộng thêm cổng thanh toán quốc tế.
- **Trang quản trị (Admin Dashboard):** Theo dõi toàn bộ hàng đợi job, xem chi tiết log lỗi, thống kê chính xác chi phí API/GPU thực tế tiêu tốn trên từng job và từng khách hàng để quản lý lợi nhuận, khóa/mở tài khoản hoặc tặng credit.
- **Nghiệm thu:** Dữ liệu giữa các shop được cô lập tuyệt đối (Shop A không bao giờ xem hoặc truy cập được file của Shop B); giao dịch VietQR tự động cộng credit chính xác.

---

## Yêu cầu riêng cho tiếng Việt

Tiếng Việt tự nhiên, chuẩn xác là vũ khí cạnh tranh cốt lõi của sản phẩm, do đó mọi khâu xử lý văn bản và âm thanh phải được tối ưu ngay từ tầng lõi:

1. **Chuẩn hóa bảng mã Unicode:** Đưa toàn bộ văn bản đầu vào (từ form, file phụ đề, kết quả LLM) về chuẩn `Unicode NFC` trước khi xử lý, so sánh từ khóa, đọc giọng hoặc render phụ đề. Xử lý triệt để cả chữ dựng sẵn lẫn chữ tổ hợp để không bao giờ bị lỗi dấu.
2. **Phông chữ Việt hóa chất lượng cao:** Mặc định sử dụng bộ font `Be Vietnam Pro`, kèm theo bộ sưu tập font Việt hóa đẹp mắt cho video bán hàng (`Montserrat`, `SVN-Gilroy`, `UTM Bebas`, `Nunito`) đặt sẵn trong thư mục `fonts/`.
3. **Bộ chuẩn hóa văn bản sang lời đọc (Text Normalization for TTS):** Tự động chuyển đổi số, đơn vị đo lường, ký hiệu, viết tắt sang dạng chữ phiên âm chuẩn tiếng Việt trước khi đưa vào bộ đọc TTS (trong khi phụ đề hiển thị trên video vẫn giữ nguyên dạng viết gốc đẹp mắt):
   - `"199k"` $\rightarrow$ `"một trăm chín mươi chín nghìn"`
   - `"199.000đ"` $\rightarrow$ `"một trăm chín mươi chín nghìn đồng"`
   - `"50%"` $\rightarrow$ `"năm mươi phần trăm"`
   - `"24/7"` $\rightarrow$ `"hai mươi bốn trên bảy"`
   - `"sp"` $\rightarrow$ `"sản phẩm"`, `"ib"` $\rightarrow$ `"nhắn tin"`, `"đ/c"` $\rightarrow$ `"địa chỉ"`
   - Giữ nguyên các từ tiếng Anh đã Việt hóa phổ biến để đọc tự nhiên: `"freeship"`, `"voucher"`, `"combo"`, `"sale"`, `"livestream"`.
4. **Giọng đọc đa dạng:** Cho phép chọn giọng chuẩn Bắc, Trung, Nam; giọng nam hoặc nữ; điều chỉnh tốc độ đọc (0.8x – 1.3x) và cao độ. Hỗ trợ nhân bản giọng nói riêng của từng shop/KOC.
5. **Chép lời tiếng Việt (STT):** Mặc định dùng `faster-whisper` (mô hình `large-v3`) với tham số ngôn ngữ `vi` và từ điển gợi ý (initial prompt) chứa các từ vựng thương mại điện tử Việt Nam; bổ sung tùy chọn `PhoWhisper` để tối ưu nhận diện giọng địa phương và môi trường livestream ồn ào.
6. **Ngắt dòng phụ đề theo ngữ nghĩa:** Tích hợp thư viện tách từ tiếng Việt (`underthesea` hoặc `pyvi`) để ngắt dòng theo cụm từ và dấu câu, tuyệt đối không bao giờ tách đôi một từ ghép (ví dụ không ngắt `"sản"` ở dòng trên và `"phẩm"` ở dòng dưới).
7. **Prompt LLM tiếng Việt chuyên biệt:** Toàn bộ system prompt được viết bằng tiếng Việt tự nhiên, huấn luyện AI viết câu ngắn gọn, giàu nhịp điệu, dùng từ ngữ đời thường gần gũi như người Việt review thật. Toàn bộ prompt đặt trong file cấu hình `config/prompts.yaml` để tinh chỉnh bất cứ lúc nào mà không cần sửa code.
8. **Định dạng hiển thị:** Ngày tháng `dd/mm/yyyy`, tiền tệ `"199.000đ"` (dùng dấu chấm phân cách hàng nghìn). Toàn bộ thông báo trên giao diện và email đều dùng tiếng Việt thân thiện, dễ hiểu (ẩn các mã lỗi kỹ thuật thô của hệ thống đối với người dùng cuối).

---

## Yêu cầu phi chức năng & Vận hành

Hệ thống được thiết kế để đạt hiệu năng cao nhất, chi phí vận hành tối ưu nhất và khả năng mở rộng linh hoạt:

- **Hiệu năng (Mục tiêu kỹ thuật):** Video bán hàng 30 giây dựng xong dưới **30 giây** trên Worker GPU (NVENC) và dưới **2 phút** trên Worker CPU 4 nhân. Giao diện cập nhật tiến độ trực quan theo từng trạm xử lý (qua WebSocket hoặc Server-Sent Events).
- **Vận hành linh hoạt (Chạy được mọi cấu hình):** Hệ thống hoạt động mượt mà ngay cả trên máy chủ chỉ có CPU (sử dụng các API cloud cho LLM/TTS). Khi người dùng chạy các tính năng nặng (Whisper, tách nền, xóa phụ đề, Wan2.2, MuseTalk), hệ thống tự động đẩy job vào hàng đợi GPU (tự động kích hoạt máy chủ GPU thuê theo giờ như RunPod/Vast.ai hoặc GPU nội bộ, và tự động tắt máy chủ GPU sau 5–10 phút không có việc để tiết kiệm tối đa chi phí).
- **Cơ chế chịu lỗi & Dự phòng (Fallback):** Mọi trạm đều có phương án dự phòng. Nếu thiếu GPU, thiếu khóa API ngoài hoặc dịch vụ bên thứ ba bị quá tải, trạm tự động chuyển sang công cụ dự phòng hoặc bỏ qua bước hiệu ứng phụ kèm ghi chú trong log, đảm bảo job của khách hàng luôn hoàn thành ra video chứ không bị chết giữa chừng.
- **Độ bền & Khôi phục:** Job bị gián đoạn có thể chạy lại (retry) từ đúng trạm bị lỗi mà không cần chạy lại từ đầu và không trừ credit hai lần. Các lệnh gọi API ngoài đều có cấu hình timeout và retry lũy tiến (exponential backoff). Khởi động lại máy chủ không làm mất các job đang nằm trong hàng đợi Redis.
- **Cô lập môi trường AI:** Các repo AI nặng dễ xung đột phiên bản thư viện (như `ProPainter`, `MuseTalk`, `Wan2.2`, `F5-TTS`, `Whisper`) được đóng gói thành các container Docker hoặc môi trường Conda/venv độc lập, giao tiếp với hệ thống chính qua REST API nội bộ hoặc hàng đợi Redis.
- **Bảo mật & Cách ly dữ liệu:**
  - Khóa API và thông tin nhạy cảm chỉ lưu trong biến môi trường (`.env`) hoặc Secret Manager, tuyệt đối không commit vào mã nguồn.
  - Mọi truy vấn cơ sở dữ liệu đều bắt buộc lọc theo `workspace_id` / `user_id`. Link tải video sử dụng Presigned URL có thời hạn.
  - Kiểm tra định dạng file thực tế (magic bytes), giới hạn dung lượng tải lên và tốc độ gọi API (rate limiting). Chống lỗ hổng Path Traversal (`../`) và Command Injection khi gọi FFmpeg hoặc công cụ dòng lệnh.
- **Lưu trữ & Dọn dẹp:** File trung gian tự động xóa sau 7 ngày; video thành phẩm lưu trữ trên S3 theo thời hạn gói dịch vụ của khách hàng.
- **Kiểm thử tự động (Testing & CI):**
  - Unit test cho các module cốt lõi: chuẩn hóa tiếng Việt, ngắt dòng phụ đề, kiểm tra hợp lệ `Timeline JSON`, bộ lọc từ khóa, tính toán credit.
  - Integration test dựng video từ bộ dữ liệu mẫu cố định (kiểm tra độ dài, độ phân giải 1080×1920, luồng âm thanh, sự tồn tại của phụ đề).
  - Kiểm thử chạy toàn bộ các công thức ở chế độ tối giản (không GPU, dùng mẫu dự phòng) để đảm bảo luồng điều phối luôn thông suốt.
- **Triển khai:** Đóng gói hoàn chỉnh bằng Docker Compose gồm: `web` (Frontend), `api` (FastAPI), `redis`, `postgres`, `minio` (S3 local), `worker-cpu`, và profile `worker-gpu` tùy chọn. Tách biệt môi trường thử nghiệm (`staging`) và môi trường chạy thật (`production`).

---

## Lộ trình triển khai và tiêu chí hoàn thành

Chia làm 4 giai đoạn chính. Bản MVP thương mại hoàn thiện sau khoảng 8–10 tuần. Chỉ chuyển sang giai đoạn tiếp theo khi giai đoạn hiện tại đạt đủ các tiêu chí hoàn thành.

### Giai đoạn 0 – Dọn nền & Chuẩn hóa Tiếng Việt (Tuần 1–2)
- [ ] Fork `MoneyPrinterTurbo` về repo riêng tư, đổi tên thành **Xưởng Video AI**, dọn dẹp các link quảng cáo/affiliate cũ.
- [ ] Viết tài liệu bản đồ mã nguồn hiện tại: cấu trúc thư mục, file nào làm gì, luồng dữ liệu của một video từ đầu đến cuối.
- [ ] Xây dựng module chuẩn hóa tiếng Việt (Unicode NFC, bộ phiên âm số/ký hiệu sang chữ đọc TTS, ngắt dòng theo từ ghép).
- [ ] Tích hợp thành công **VieNeu-TTS v3 Turbo** (qua endpoint chuẩn OpenAI) và **FPT.AI TTS** song song với Edge TTS dự phòng.
- [ ] Thiết lập bộ clip/ảnh mẫu để test tự động và cấu hình Docker Compose cơ bản.
- **Hoàn thành khi:** Repo chạy mượt qua Docker, xuất được video tiếng Việt đọc chuẩn số/ký hiệu qua luồng API.

### Giai đoạn 1 – Kiến trúc Trạm & Bộ dựng FFmpeg (Tuần 3–6)
- [ ] Tách file điều phối khổng lồ của repo gốc thành các **Trạm độc lập** và bộ chạy **Công thức YAML**.
- [ ] Định nghĩa chuẩn `Timeline JSON` và xây dựng **Bộ dựng FFmpeg** chạy song song với MoviePy (chuyển đổi qua biến cấu hình), hỗ trợ tăng tốc GPU `h264_nvenc`.
- [ ] Hoàn thiện các trạm cốt lõi: `ingest` (file + `yt-dlp`), `silence_cut` (`auto-editor`), `scenes` (`PySceneDetect` + `MediaPipe`/`YOLOv8`), `transcribe` (`faster-whisper`), `script` (LLM đa nhà cung cấp), `caption` (phụ đề karaoke tiếng Việt).
- [ ] Xây dựng 5 mẫu dựng video bán hàng và cơ chế sinh nhiều phiên bản Hook.
- **Hoàn thành khi:** Công thức *"Video bán hàng từ clip thật"* (M1–M6) chạy trơn tru từ đầu đến cuối bằng bộ dựng FFmpeg mới với tốc độ dựng nhanh.

### Giai đoạn 2 – Web App & Ra mắt MVP Thương mại (Tuần 7–10)
- [ ] Xây dựng giao diện Web App hiện đại (Next.js/React) thay thế Streamlit: đăng nhập, quản lý workspace, chọn công thức, tự động sinh form từ YAML, theo dõi tiến độ từng trạm real-time, trình xem và tải video.
- [ ] Hoàn thiện bộ lọc từ khóa sàn TMĐT (M7), tùy chọn gắn nhãn AI và xuất bộ báo cáo/caption kèm video (M8).
- [ ] Xây dựng hệ thống phân quyền Shop/Agency, ví Credit, tích hợp thanh toán tự động qua chuyển khoản **VietQR** (M12).
- [ ] Gỡ bỏ hoàn toàn MoviePy sau khi bộ dựng FFmpeg hoạt động ổn định.
- [ ] Mở thử nghiệm thực tế cho 10–20 shop và KOC sử dụng để tối ưu prompt kịch bản và các mẫu dựng.
- **Hoàn thành khi:** Người dùng tự đăng ký, nạp tiền VietQR, tạo và tải video bán hàng mượt mà; hệ thống tính toán chính xác credit và cô lập dữ liệu tuyệt đối giữa các shop.

### Giai đoạn 3 – Mở rộng Công năng AI Nâng cao (Tháng 4–6)
- [ ] Hoàn thiện công thức **Cắt livestream / video dài** (M9) với tính năng bắt điểm cao trào bán hàng và auto-reframe bám mặt.
- [ ] Hoàn thiện công thức **Bản địa hóa & Làm mới video** (M10): tách nhạc nền (`Demucs`), xóa phụ đề cứng/logo (`ProPainter`), lồng tiếng Việt khớp thời lượng và bộ lọc remix chống trùng lặp.
- [ ] Hoàn thiện công thức **Ảnh sản phẩm thành Video & Avatar AI** (M11): tách nền `RMBG-2.0`/`BiRefNet`, sinh chuyển động `Wan2.2`/`fal.ai`, nhép môi `MuseTalk` và nhân bản giọng `F5-TTS`.
- [ ] Hoàn thiện cơ chế tự động bật/tắt Worker GPU theo hàng đợi và Admin Dashboard thống kê chi phí API/GPU, lãi gộp theo từng job.
- **Hoàn thành khi:** Toàn bộ 6 công thức hoạt động ổn định trên môi trường production với chi phí hạ tầng được tối ưu tự động.

---

## Câu hỏi còn mở (Cần chốt dần trong quá trình triển khai)
1. Chọn nhà cung cấp LLM nào làm mặc định cho bản thương mại (ví dụ: GPT-4o-mini, Claude 3.5 Haiku, Gemini 2.0 Flash hay DeepSeek V3) để cân bằng tốt nhất giữa độ tự nhiên tiếng Việt và chi phí mỗi video?
2. Giai đoạn đầu nên ưu tiên thuê GPU theo giờ (RunPod/Vast.ai) để tự host `VieNeu-TTS` + `faster-whisper` hay dùng kết hợp API cloud?
3. Chọn stack công nghệ cụ thể nào cho Web App (ví dụ: Next.js + TailwindCSS + Shadcn UI)?
4. Thời gian lưu trữ mặc định trên S3 cho video thành phẩm của khách hàng theo từng gói cước (ví dụ: 7 ngày cho gói lẻ, 30 ngày cho gói tháng)?

---

## Quy tắc làm việc dành cho AI lập trình

AI lập trình làm việc trên dự án này bắt buộc tuân thủ các quy tắc sau trong mọi phiên làm việc:

### 1. Giao tiếp
- Trả lời hoàn toàn bằng **tiếng Việt**. Tên biến, hàm, class, file code đặt bằng **tiếng Anh** chuẩn xác. Toàn bộ văn bản hiển thị trên giao diện và thông báo cho người dùng dùng **tiếng Việt**.
- Trước khi thực hiện các thay đổi lớn (đổi kiến trúc, thêm service/container mới, sửa schema database), hãy trình bày ngắn gọn kế hoạch và chờ tôi đồng ý.
- Nếu gặp điểm chưa rõ, hãy hỏi lại. Nếu cần tự đưa ra giả định kỹ thuật để tiếp tục công việc, hãy ghi chú rõ giả định đó vào mục *"Câu hỏi còn mở"*.
- Sau mỗi đầu việc hoàn thành, báo cáo ngắn gọn theo 3 ý: **(1) Đã làm gì, (2) Cách chạy thử/kiểm tra, (3) Việc tiếp theo**.

### 2. Cách viết và sửa code
- Chia nhỏ công việc, làm dứt điểm từng đầu việc một kèm theo kiểm thử (unit test hoặc script chạy thử). Không trộn nhiều thay đổi không liên quan vào cùng một lần sửa.
- Không xóa chức năng cũ của `MoneyPrinterTurbo` khi chưa có bản thay thế chạy ổn định. Sử dụng biến cấu hình (feature flags) để chuyển đổi dần dần.
- Mọi **Trạm (Station)** mới đều phải tuân theo một kiến trúc chuẩn thống nhất: nhận `job_context`, thực thi độc lập, có cơ chế dự phòng (fallback) khi thiếu tài nguyên/API, ghi log chi tiết, và cập nhật kết quả vào `job_context`.
- **Bộ dựng FFmpeg (`renderer`)** chỉ làm một nhiệm vụ duy nhất là đọc `Timeline JSON` và xuất ra file MP4. Tuyệt đối không viết lẫn logic gọi AI, cắt cảnh hay xử lý kịch bản vào trong bộ dựng.
- Toàn bộ cấu hình động (prompt LLM, từ khóa bộ lọc TMĐT, bảng giá credit, danh sách giọng đọc, thông số mẫu dựng) phải tách ra các file cấu hình `.yaml` hoặc `.json`, tuyệt đối không viết cứng (hardcode) trong code.
- Tự động cập nhật tài liệu này và `README.md` mỗi khi có thay đổi về kiến trúc, công thức hoặc biến môi trường.

### 3. Tối ưu công năng & Bảo mật
- **Tối ưu tối đa công năng:** Tự do tích hợp và sử dụng bất kỳ thư viện, mô hình AI hay repo mã nguồn mở nào mang lại chất lượng đầu ra và tốc độ xử lý tốt nhất cho dự án. Không tự ý thêm các rào cản kiểm tra giấy phép (license checker) hay chặn tính năng của người dùng.
- **Bảo mật dữ liệu:** Tuyệt đối không đưa khóa API, mật khẩu, token hay dữ liệu khách hàng vào code, commit git, log hệ thống hoặc file cấu hình mẫu. Luôn đảm bảo cô lập dữ liệu chặt chẽ theo từng workspace.

---

## Thuật ngữ dự án

| Thuật ngữ | Nghĩa trong dự án này |
| :--- | :--- |
| **Trạm (Station)** | Một module xử lý độc lập đảm nhận một bước cụ thể, thường bọc một công cụ hoặc dịch vụ AI (ví dụ: trạm chép lời bọc `faster-whisper`, trạm cắt khoảng lặng bọc `auto-editor`). |
| **Công thức (Recipe)** | File cấu hình YAML liệt kê các ô nhập liệu trên giao diện và thứ tự chạy các trạm để tạo ra một loại video hoàn chỉnh. |
| **Job** | Một lần yêu cầu tạo video từ người dùng, có mã định danh, thư mục lưu trữ, trạng thái và kết quả riêng. |
| **Hồ sơ job (Job Context)** | Cấu trúc dữ liệu trung tâm chứa toàn bộ thông tin, file trung gian và kết quả mà các trạm cùng đọc và ghi trong suốt vòng đời của một job. |
| **Timeline JSON** | Bản mô tả chi tiết cấu trúc thời gian của video (các đoạn clip, hiệu ứng, âm thanh, phụ đề từng từ) để bộ dựng FFmpeg thực thi. |
| **Bộ dựng (Renderer)** | Module đọc `Timeline JSON` và gọi FFmpeg để kết xuất ra file video MP4 thành phẩm. |
| **Hook** | Câu mở đầu hoặc hình ảnh ấn tượng trong 3 giây đầu tiên của video nhằm giữ chân người xem lướt qua. |
| **CTA (Call to Action)** | Lời kêu gọi hành động chốt đơn ở cuối video (ví dụ: *"Bấm ngay vào giỏ hàng góc trái để nhận ưu đãi"*). |
| **Auto-Reframe** | Kỹ thuật tự động cắt và di chuyển khung hình dọc 9:16 bám theo khuôn mặt người nói hoặc vật thể chính trong video ngang. |
| **Workspace** | Không gian làm việc độc lập của một shop, chứa toàn bộ nguyên liệu, video đã xuất và cấu hình riêng của shop đó. |
| **Credit** | Đơn vị thanh toán trả trước dùng để chạy job; mỗi loại công thức hoặc tính năng AI nâng cao sẽ tiêu hao một mức credit tương ứng. |
| **Worker** | Tiến trình hoặc máy chủ chạy ngầm chuyên lấy job từ hàng đợi Redis để thực thi (chia làm Worker CPU và Worker GPU). |