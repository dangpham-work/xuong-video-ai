# Xưởng Video AI

Xưởng Video AI turns clips, product photos, and video links into Vietnamese vertical short videos for TikTok Shop, Shopee Video, Reels, and Shorts. It is developed from MoneyPrinterTurbo.

## Install

```bash
uv sync --frozen
cp config.example.toml config.toml
```

## Run

```bash
uv run python main.py
uv run streamlit run webui/Main.py
```

The API runs at <http://127.0.0.1:8080>; API documentation is available at `/docs`.

## Smoke test

```bash
uv run python scripts/xvai/smoke_api.py
```

## Credits

Forked from [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Distributed under the MIT License; the original copyright notice remains in `LICENSE`.
