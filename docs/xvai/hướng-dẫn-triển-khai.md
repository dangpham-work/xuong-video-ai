# Hướng dẫn đưa Xưởng Video AI lên chạy thật để kinh doanh

Viết ngày 10/12/2026. Dành cho Đăng: làm theo thứ tự từ trên xuống. Phần nào AI làm được thì đã có sẵn trong repo; tài liệu này chỉ liệt kê việc **Đăng phải tự làm** (thuê máy, mở tài khoản, giấy tờ, khóa bí mật).

## 0. Bán được gì ngay hôm nay

| Công thức | Trạng thái | Bán được chưa |
| :--- | :--- | :--- |
| Video bán hàng từ clip thật (`ban_hang_tu_clip`) | Đã nghiệm thu GĐ1 và GĐ2 (13/13 tiêu chí, Playwright 12/12) | **Được**, sau khi làm xong mục 1–6 |
| Edit video nói chuyện (`edit_noi_chuyen`), cắt livestream (`cat_livestream`) | Chạy thật trên CPU với Whisper `small` (10/12/2026); Whisper `small` còn nghe sai vài từ | Bán thử được, sau khi Đăng xem video thật; nên có GPU để dùng `large-v3` |
| Video từ ảnh (`anh_thanh_video`) | Chạy được trên CPU; ảnh giữ nền gốc, chuyển động là zoom chậm | Bán thử được; tách nền và chuyển động AI cần GPU |
| Lồng tiếng Việt (`ban_dia_hoa_video`) | Lồng tiếng chạy thật với giọng VieNeu (nguồn tiếng Việt); bước dịch mới test với LLM giả | Chưa, cần khóa LLM và Đăng nghe thử |
| Nhân vật ảo (`avatar_ban_hang`) | Không có GPU thì nhân vật **không nhép môi** | Chưa. Bản production đã ẩn sẵn công thức này; muốn mở thì đặt `XVAI_HIDDEN_RECIPES=` (để trống) trong `.env`. Muốn chỉ bán một vài công thức thì liệt kê mã các công thức cần ẩn, cách nhau dấu phẩy |

Ẩn một công thức: xóa file tương ứng trong `recipes/` trên máy chủ (giữ lại bản gốc trong Git).

Đề xuất: mở bán bản `ban_hang_tu_clip` trước cho 10–20 shop thử, thu phản hồi, rồi mới bật thêm công thức.

## 1. Danh sách Đăng cần chuẩn bị (điền một lượt)

| # | Thứ cần có | Vì sao | Gợi ý | Đăng điền |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Máy chủ (VPS)** Ubuntu 24.04, tối thiểu 4 vCPU, 8 GB RAM, 80 GB SSD; nên có 8 vCPU, 16 GB (ví dụ Bizfly Cloud VPS Gói 11: 8 vCPU, 16 GB, SSD 100 GB, 900.000 đ/tháng chưa VAT, [trang giá](https://bizflycloud.vn/cloud-vps) xem ngày 10/12/2026) | Chạy web, API, worker dựng video, giọng VieNeu (CPU) | Nhà cung cấp ở Việt Nam để shop tải video nhanh. Một job 3 phiên bản tốn khoảng 3 phút 45 giây trên 4 nhân (đo 06/12/2026), tức khoảng 15 job/giờ cho mỗi worker | |
| 2 | **Tên miền** (vd. `xuongvideo.vn`) và quyền sửa DNS | HTTPS, link gửi khách | Tạo bản ghi `A` trỏ về IP máy chủ | |
| 3 | **Tài khoản ngân hàng nhận tiền** + mã BIN ngân hàng | Khách nạp credit qua VietQR | BIN tra ở napas.com.vn hoặc vietqr.io | |
| 4 | **Tài khoản Sepay** nối với tài khoản ngân hàng ở dòng 3, tạo webhook | Tự cộng credit khi có tiền về | Webhook URL: `https://<tên miền>/api/app/webhooks/sepay`, kiểu xác thực "API Key" | |
| 5 | **Khóa LLM** để viết kịch bản (không có thì dùng mẫu soạn sẵn, vẫn chạy) | Kịch bản tự nhiên hơn | Gemini, DeepSeek hoặc OpenAI; đặt trong `config.toml` trên máy chủ | |
| 6 | **Email quản trị** (tài khoản Đăng tự đăng ký trên web) | Mở trang `/quan-tri` | | |
| 7 | **Giấy tờ kinh doanh** | Thu tiền hợp pháp, xuất hóa đơn | Xem mục 7 | |
| 8 | Nơi chép bản sao lưu ra khỏi máy chủ | Máy chủ hỏng vẫn còn dữ liệu ví và giao dịch | Ổ đám mây hoặc kho kiểu S3 | |
| 9 | **Nhạc nền có quyền dùng thương mại** (vài file mp3) | 29 bài kèm repo gốc lấy từ YouTube (README cũ của repo gốc ghi vậy), **không được dùng để bán** | Mua gói nhạc có giấy phép thương mại, hoặc nhạc CC0; chép vào `storage/nhac_ban_quyen/`. Để trống thì video không có nhạc | |
| 10 | **Tài khoản gửi email (SMTP)** và địa chỉ gửi theo tên miền | Thư xác nhận email (mở dùng thử) và đặt lại mật khẩu. Thiếu thì web không khởi động | Dịch vụ gửi thư bất kỳ có SMTP cổng 587; thêm bản ghi SPF và DKIM theo hướng dẫn của họ để thư không vào hộp rác | |
| 11 | (Sau) Máy GPU hoặc khóa fal.ai | Bật bản AI thật cho 5 công thức mới | Xem mục 8 | |

Không gửi khóa, mật khẩu hay số tài khoản vào chat với AI. Đăng tự gõ chúng vào file `.env` trên máy chủ.

## 2. Cài máy chủ (khoảng 30 phút)

Chạy trên máy chủ, với quyền `sudo`:

```bash
# Docker chính thức (script cài của Docker: thêm kho apt và cài docker-ce, compose plugin)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER          # cho user hiện tại dùng docker không cần sudo; đăng nhập lại
sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable   # tường lửa: chỉ mở SSH, HTTP, HTTPS
sudo mkdir -p /opt/xvai && sudo chown $USER /opt/xvai    # tạo thư mục và giao cho user hiện tại
git clone https://github.com/dangpham-work/xuong-video-ai.git /opt/xvai && cd /opt/xvai
cp config.example.toml config.toml
mkdir -p storage/nhac_ban_quyen        # chép nhạc có quyền dùng vào đây
```

## 3. Điền bí mật

Tạo file `/opt/xvai/.env` (chỉ nằm trên máy chủ, đã có trong `.gitignore`):

```bash
XVAI_DOMAIN=xuongvideo.vn
XVAI_PG_PASSWORD=<chuỗi ngẫu nhiên dài, tạo bằng: openssl rand -hex 24>
XVAI_SEPAY_API_KEY=<khóa API webhook bạn đặt trong Sepay>
XVAI_BANK_BIN=<mã BIN 6 số>
XVAI_BANK_ACCOUNT=<số tài khoản>
XVAI_BANK_ACCOUNT_NAME=<TÊN CHỦ TÀI KHOẢN, IN HOA KHÔNG DẤU>
XVAI_SMTP_HOST=<máy chủ SMTP>
XVAI_SMTP_PORT=587
XVAI_SMTP_USER=<tên đăng nhập SMTP>
XVAI_SMTP_PASSWORD=<mật khẩu SMTP>
XVAI_MAIL_FROM="Xưởng Video AI <no-reply@xuongvideo.vn>"
XVAI_WEBHOOK_SECRET=<chuỗi ngẫu nhiên, tạo bằng: openssl rand -hex 32; đổi là mọi shop phải lấy lại khóa webhook>
XVAI_KEYS_SECRET=<chuỗi ngẫu nhiên khác, tạo bằng: openssl rand -hex 32; mã hóa khóa AI của khách gói Tự có khóa, mất hoặc đổi là mọi shop phải nhập lại khóa AI; sao lưu cùng database>
```

Rồi `chmod 600 .env` (chỉ chủ file đọc được).

Khóa LLM: mở `config.toml`, mục `[app]`, đặt `llm_provider = "gemini"` (hoặc nhà cung cấp khác) và khóa tương ứng (vd. `gemini_api_key = "…"`).

## 4. Chạy

```bash
docker compose -f compose.yaml -f compose.staging.yaml -f compose.production.yaml --profile vieneu up -d --build
```

- `-f` chồng ba file: cấu hình gốc, lớp staging (bắt buộc đủ biến bí mật), lớp production (Caddy HTTPS, đóng cổng nội bộ).
- `--profile vieneu` bật giọng VieNeu chạy CPU (lần đầu build khoảng 10 phút, tải model khoảng 1 GB).
- `-d` chạy nền; `--build` dựng image từ mã nguồn.

Tải model chép lời (một lần, khoảng 480 MB, giấy phép MIT). Thiếu model thì ba công thức dùng lời gốc của video mất phụ đề hoặc báo lỗi, và khách không tạo được giọng riêng (máy chủ phải nghe được câu đồng ý):

```bash
docker compose exec worker-cpu python3 -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir='models/whisper-small')"
```

Kiểm: `docker compose ps` thấy mọi dịch vụ `running`/`healthy`; mở `https://<tên miền>` thấy trang giới thiệu có ổ khóa HTTPS và bảng giá.

### Diễn tập trên máy trước khi lên máy chủ (T4.8, T5.8)

Chạy trọn các tiêu chí bán hàng bằng webhook Sepay giả, trên một bản clone sạch, không đụng dữ liệu thật:

```bash
git clone <repo> nt && cd nt
printf 'XVAI_SEPAY_API_KEY=e2e-sepay-key\nXVAI_BANK_BIN=970436\nXVAI_BANK_ACCOUNT=0000000000\nXVAI_BANK_ACCOUNT_NAME=THU\nXVAI_WEBHOOK_SECRET=%s\nXVAI_KEYS_SECRET=%s\n' \
  "$(openssl rand -hex 32)" "$(openssl rand -hex 32)" > .env
XVAI_PG_PORT=5434 docker compose -p xvai-nt up -d --build
uv run python scripts/xvai/nghiem_thu_api.py --sepay-key e2e-sepay-key --compose-project xvai-nt
cd web && XVAI_E2E_BASE_URL=http://127.0.0.1:3000 XVAI_E2E_COMPOSE_DIR=.. npx playwright test
```

- `-p xvai-nt`: tên project riêng, để không lẫn với stack đang dùng. Máy đã có container tên cố định (`xvai-redis`, `xvai-postgres`…) thì thêm file override đặt `container_name: !reset null` cho các dịch vụ đó.
- `XVAI_PG_PORT=5434`: đổi cổng Postgres nếu 5433 đang bận (vd. database test).
- Script in từng tiêu chí ĐẠT/TRƯỢT: mua gói qua webhook, khóa API chỉ hiện một lần, `Idempotency-Key`, tạo job và tải MP4 bằng khóa, cô lập shop, mã lỗi 401/402, video cũ vẫn tải khi hết gói, MCP, gói Tự có khóa không dùng khóa của Xưởng.
- Xong thì tắt: `docker compose -p xvai-nt down -v` (`-v` xóa luôn volume dữ liệu thử của project này).

## 5. Tài khoản quản trị và thử chuyển khoản thật

1. Đăng ký tài khoản của Đăng trên web. Thư xác nhận phải tới trong vài phút; bấm link thì shop có gói dùng thử 15 credit. Không thấy thư thì xem hộp rác, rồi `docker compose logs api | grep "gửi được thư"`.
2. Cấp quyền quản trị: `docker compose exec api python -m app.xvai.saas.admin promote <email của Đăng>`.
3. Vào trang Ví, chọn gói 50.000 đ, chuyển khoản đúng nội dung `XV…` hiện trên mã QR.
4. Trong vòng vài giây, số dư phải tăng 50 credit (nạp lẻ chỉ mở khi shop có gói, gói dùng thử cũng được); trang `/quan-tri` thấy giao dịch. Không tăng thì xem `docker compose logs api | grep sepay`.
5. Tạo một video `ban_hang_tu_clip` bằng clip thật, tải về xem trên điện thoại.

## 6. Vận hành hằng ngày

| Việc | Lệnh hoặc chỗ xem |
| :--- | :--- |
| Sao lưu database mỗi đêm | `crontab -e` thêm: `0 3 * * * cd /opt/xvai && ./scripts/xvai/backup_db.sh >> backups/backup.log 2>&1`, rồi chép `backups/` ra nơi khác |
| Đoạn ghi âm giọng riêng | Nằm ở `storage/xvai_jobs/<shop>/voices/`, **không** có trong bản sao lưu database. Mất file thì khách xóa giọng cũ và ghi âm lại |
| Khôi phục từ bản sao lưu (vào database **trống**) | `zcat backups/<file>.sql.gz \| docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U xvai -d xvai` |
| Thêm worker khi job xếp hàng lâu | `docker compose … up -d --scale worker-cpu=2` (mỗi worker cần khoảng 4 nhân) |
| Cập nhật bản mới | `git pull && docker compose -f … -f … -f … --profile vieneu up -d --build` (migration tự chạy) |
| Xem lỗi | `docker compose logs -f api worker-cpu`; trang `/quan-tri` |
| Hoàn credit job lỗi quá 24 giờ, xóa file khách quá hạn | Tự chạy mỗi giờ (dịch vụ `cleanup`); kiểm bằng `docker compose logs cleanup` |
| Lãi gộp theo job | Trang `/quan-tri`; đơn giá chi phí sửa ở `config/xvai/chi_phi.yaml` |
| Video cũ tự xóa | Theo `config/xvai/luu_tru.yaml` (gói lẻ 7 ngày, gói tháng 30 ngày) |
| Đổi giá, credit, thời hạn gói tháng và dùng thử | `config/xvai/goi.yaml`; trang giới thiệu tự lấy giá mới sau khi khởi động lại `api` |
| Khách chuyển thiếu tiền gói | Trang `/quan-tri`, mục đối soát: chọn "Mở <tên gói>" hoặc nạp lẻ |
| Đổi giá gói nạp | `config/xvai/thanh_toan.yaml`; đổi giá credit mỗi video: `config/xvai/bang_gia.yaml` |

## 7. Giấy tờ và luật (Đăng tự kiểm, AI không thay được luật sư hay kế toán)

Các mục dưới đây là việc thường gặp khi bán dịch vụ số ở Việt Nam. Trước khi thu tiền, Đăng nên hỏi một kế toán hoặc luật sư để chắc chắn:

- **Đăng ký kinh doanh** (hộ kinh doanh hoặc công ty) và **hóa đơn điện tử** cho khoản tiền khách nạp.
- **Thông báo website thương mại điện tử** với Bộ Công Thương (online.gov.vn) nếu website bán dịch vụ có thu tiền.
- **Chính sách bảo mật dữ liệu cá nhân** (Nghị định 13/2023/NĐ-CP) và **điều khoản sử dụng**: ghi rõ video lưu bao lâu, ai xem được, khách xóa dữ liệu thế nào. Cần hai trang này trên web trước khi mở bán.
  Hai trang đã có bản nháp (`/dieu-khoan`, `/chinh-sach-bao-mat`); **Đăng điền tên đơn vị, mã số thuế, liên hệ ở `web/src/lib/legal.ts`** rồi nhờ luật sư đọc lại.
- **Repo đang công khai** trên GitHub: ai cũng đọc được code và bảng giá. Cân nhắc chuyển lại riêng tư trước khi mở bán (khi đó CI tính vào hạn mức phút).
- **Nội dung khách đăng**: điều khoản cấm dùng clip không có quyền; công thức bản địa hóa đã có ô xác nhận quyền.
- **Nhãn AI**: luật sàn (TikTok, Shopee) về nội dung tạo bằng AI; nhãn đã có công tắc trong công thức.
- **Giấy phép phần mềm**: các model và thư viện đã kiểm ở bảng giấy phép trong `bối-cảnh.md`; Edge TTS không dùng cho khách trả tiền (giọng mặc định đã là VieNeu).

## 8. Bật AI thật cho 5 công thức mới (sau khi bán ổn)

Năm công thức mới gọi model nặng qua dịch vụ HTTP ngoài (`config/xvai/dich_vu_ai.yaml`). Chưa có thì công thức vẫn ra video bằng phương án CPU. Khi muốn bật:

1. Thuê GPU theo giờ (RunPod; Đăng đã thử RTX 2000 Ada ngày 08/12/2026).
2. Cài máy chủ GPU theo [`gpu_server/README.md`](../../gpu_server/README.md); bắt đầu với `cutout` và `separate`.
3. Đặt `XVAI_SVC_<TÊN>_URL` và `XVAI_AI_TOKEN` trong `.env`, khởi động lại `api` và `worker-cpu`.
4. Muốn tự bật pod khi có job cần GPU và tự Stop sau 10 phút rảnh: đặt thêm `RUNPOD_API_KEY` và `XVAI_RUNPOD_POD_ID` trong `.env`. Code chỉ Stop, không Terminate. Mới test với API giả; lần đầu bật hãy ngồi xem trang RunPod để chắc pod có tắt. Bật tính năng này là cho phép máy chủ tự tiêu tiền GPU, nên đặt hạn mức chi ở RunPod trước.

Máy chủ GPU mới test với model giả, chưa chạy trên GPU thật. Trước khi bán nhân vật ảo, phải làm rõ quyền thương mại của trọng số MuseTalk (bảng giấy phép trong `bối-cảnh.md`).
