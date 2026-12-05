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

## Ghi công

Fork từ [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Phân phối theo giấy phép MIT; giữ nguyên ghi nhận bản quyền trong file `LICENSE`.
