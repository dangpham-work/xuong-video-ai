#!/usr/bin/env bash
# Cài máy chủ GPU trên pod RunPod (Ubuntu, CUDA 12.x). Mọi thứ nằm ở ổ /workspace nên còn sau khi Stop pod.
#   ./setup.sh cutout separate          # chỉ nhóm nhẹ (chạy được trên GPU 8–16 GB)
#   ./setup.sh cutout separate motion lipsync desub
# CHƯA CHẠY THỬ trên pod thật (10/12/2026): lần đầu hãy cài từng nhóm một.
set -euo pipefail
ROOT="${XVAI_GPU_ROOT:-/workspace/xvai}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export HF_HOME="$ROOT/hf" PIP_NO_CACHE_DIR=1
MUSETALK_SHA=c7513c27150a86d8c11222a5058940269fd06196
VSR_SHA=66241f64c1be5ea6673bb33d10862324258e97ad
[ $# -gt 0 ] || { echo "Cách dùng: $0 cutout separate [motion] [lipsync] [desub]" >&2; exit 2; }
mkdir -p "$ROOT"
apt-get update && apt-get install -y ffmpeg git curl libgl1 libglib2.0-0
command -v uv >/dev/null || pip install uv

clone() {  # clone <url> <commit> <thư mục>: ghim đúng commit
  [ -d "$3/.git" ] || git clone "$1" "$3"
  git -C "$3" fetch origin && git -C "$3" checkout --detach "$2"
}

[ -d "$ROOT/venv" ] || uv venv --python 3.11 "$ROOT/venv"
uv pip install --python "$ROOT/venv" torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
uv pip install --python "$ROOT/venv" -r "$HERE/requirements.txt"

for service in "$@"; do
  case "$service" in
    cutout|separate|motion) ;;   # model tự tải ở lần gọi đầu vào $HF_HOME và $TORCH_HOME
    lipsync)
      clone https://github.com/TMElyralab/MuseTalk "$MUSETALK_SHA" "$ROOT/MuseTalk"
      [ -d "$ROOT/venv-musetalk" ] || uv venv --seed --python 3.10 "$ROOT/venv-musetalk"
      ( cd "$ROOT/MuseTalk" && export PATH="$ROOT/venv-musetalk/bin:$PATH" VIRTUAL_ENV="$ROOT/venv-musetalk"
        pip install torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
        pip install -r requirements.txt && pip install -U openmim
        mim install mmengine "mmcv==2.0.1" "mmdet==3.1.0" "mmpose==1.1.0"
        # Script gốc tải trọng số qua một máy gương; đổi về Hugging Face chính thức.
        sed 's#https://hf-mirror.com#https://huggingface.co#' download_weights.sh | bash )
      ;;
    desub)
      clone https://github.com/YaoFANGUK/video-subtitle-remover "$VSR_SHA" "$ROOT/video-subtitle-remover"
      [ -d "$ROOT/venv-vsr" ] || uv venv --python 3.12 "$ROOT/venv-vsr"
      uv pip install --python "$ROOT/venv-vsr" paddlepaddle==3.0.0 --index-url https://www.paddlepaddle.org.cn/packages/stable/cpu/
      uv pip install --python "$ROOT/venv-vsr" torch==2.7.0 torchvision==0.22.0 --index-url https://download.pytorch.org/whl/cu128
      uv pip install --python "$ROOT/venv-vsr" -r "$ROOT/video-subtitle-remover/requirements.txt"
      ;;
    *) echo "Không có dịch vụ: $service" >&2; exit 2 ;;
  esac
done
echo "Xong. Chạy máy chủ: $HERE/start.sh"
