# Xưởng Video AI

Xưởng Video AI biến clip, ảnh sản phẩm và link video thành video ngắn dọc tiếng Việt, phục vụ TikTok Shop, Shopee Video, Reels và Shorts. Dự án phát triển từ MoneyPrinterTurbo.

## Cài đặt

```bash
uv sync --frozen
cp config.example.toml config.toml
```

## Chạy

```bash
uv run python main.py
uv run streamlit run webui/Main.py
```

API chạy tại <http://127.0.0.1:8080>; tài liệu API ở `/docs`.

## Chạy bằng Docker

```bash
docker compose up -d
```

Lệnh này chạy API, WebUI và Redis; lần đầu build có thể lâu. Để thêm giọng VieNeu:

```bash
docker compose --profile vieneu up -d
```

Lần build VieNeu đầu tiên mất khoảng 10 phút, tải model khoảng 1 GB; container dùng khoảng 1,5 GB RAM khi rảnh. Các cổng mặc định chỉ mở trên `127.0.0.1`: API `8080`, WebUI `8501`, VieNeu `8000`. Đổi cổng bằng các biến `XVAI_API_PORT`, `XVAI_WEBUI_PORT`, `XVAI_VIENEU_PORT`.

Đặt khóa, ví dụ `FPTAI_API_KEY`, trong file `.env`; không ghi khóa vào `compose.yaml` hoặc commit file chứa khóa. Nếu chưa có `config.toml`, API tự chép từ `config.example.toml` khi khởi động.

Xem trạng thái bằng `docker compose ps`, theo dõi log API bằng `docker compose logs -f api`. Dừng các dịch vụ bằng `docker compose stop`; dữ liệu được giữ lại.

## Smoke test

```bash
uv run python scripts/xvai/smoke_api.py
```

## Giọng VieNeu

Khởi chạy server bằng `docker compose --profile vieneu up -d` hoặc dùng repo VieNeu-TTS với profile `api-cpu`. Trong Xưởng, chọn nhà cung cấp **VieNeu TTS** và giọng dạng `vieneu:<tên>` (ví dụ `vieneu:Trúc Ly`). Server CPU chỉ đọc một luồng và audio có watermark. VieNeu-TTS dùng giấy phép Apache-2.0.

## Ghi công

Fork từ [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Phân phối theo giấy phép MIT; giữ nguyên ghi nhận bản quyền trong file `LICENSE`.
