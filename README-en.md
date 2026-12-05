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

## VieNeu voice

Start the server with `docker compose --profile vieneu up -d`, or run the VieNeu-TTS repository with its `api-cpu` profile. In Xưởng, select **VieNeu TTS** and choose a voice such as `vieneu:Trúc Ly`. The CPU server reads one request at a time, and generated audio includes a watermark. VieNeu-TTS is licensed under Apache-2.0.

## Credits

Forked from [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Distributed under the MIT License; the original copyright notice remains in `LICENSE`.
