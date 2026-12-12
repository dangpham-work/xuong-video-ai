#!/usr/bin/env bash
# Chạy máy chủ GPU ở cổng 8000. Đặt làm Start Command của pod để tự chạy mỗi lần pod bật lại.
set -euo pipefail
: "${XVAI_AI_TOKEN:?Thiếu XVAI_AI_TOKEN (cùng giá trị với .env của máy chủ web)}"
ROOT="${XVAI_GPU_ROOT:-/workspace/xvai}"
export XVAI_GPU_ROOT="$ROOT" HF_HOME="$ROOT/hf" TORCH_HOME="$ROOT/torch"
# Pod Stop rồi bật lại thì mất gói hệ thống, chỉ còn /workspace.
command -v ffmpeg >/dev/null || { apt-get update && apt-get install -y ffmpeg libgl1 libglib2.0-0; }
cd "$(dirname "$0")"
exec "$ROOT/venv/bin/uvicorn" server:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1
