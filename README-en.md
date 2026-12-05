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

## Run with Docker

```bash
docker compose up -d
```

This starts the API, WebUI, and Redis; the first build may take a while. To add the VieNeu voice service:

```bash
docker compose --profile vieneu up -d
```

The first VieNeu build takes about 10 minutes and downloads a model of about 1 GB; its container uses about 1.5 GB of RAM while idle. By default, ports are exposed only on `127.0.0.1`: API `8080`, WebUI `8501`, and VieNeu `8000`. Change them with `XVAI_API_PORT`, `XVAI_WEBUI_PORT`, and `XVAI_VIENEU_PORT`.

Put keys such as `FPTAI_API_KEY` in the `.env` file; do not put keys in `compose.yaml` or commit files containing them. If `config.toml` is missing, the API copies it from `config.example.toml` on startup.

Check status with `docker compose ps` and follow API logs with `docker compose logs -f api`. Stop the services with `docker compose stop`; data is retained.

## Smoke test

```bash
uv run python scripts/xvai/smoke_api.py
```

## VieNeu voice

Start the server with `docker compose --profile vieneu up -d`, or run the VieNeu-TTS repository with its `api-cpu` profile. In Xưởng, select **VieNeu TTS** and choose a voice such as `vieneu:Trúc Ly`. The CPU server reads one request at a time, and generated audio includes a watermark. VieNeu-TTS is licensed under Apache-2.0.

## Credits

Forked from [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo). Distributed under the MIT License; the original copyright notice remains in `LICENSE`.
