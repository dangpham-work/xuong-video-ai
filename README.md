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

## Smoke test

```bash
uv run python scripts/xvai/smoke_api.py
```

## Giọng VieNeu

Khởi chạy server bằng `docker compose --profile vieneu up -d` hoặc dùng repo VieNeu-TTS với profile `api-cpu`. Trong Xưởng, chọn nhà cung cấp **VieNeu TTS** và giọng dạng `vieneu:<tên>` (ví dụ `vieneu:Trúc Ly`). Server CPU chỉ đọc một luồng và audio có watermark. VieNeu-TTS dùng giấy phép Apache-2.0.

## Ghi công

Fork từ [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Phân phối theo giấy phép MIT; giữ nguyên ghi nhận bản quyền trong file `LICENSE`.
