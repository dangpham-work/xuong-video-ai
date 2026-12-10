"""Năm dịch vụ AI. Mỗi hàm nhận (file vào, tham số, thư mục làm việc) và trả đường dẫn file ra.

Model nạp lười ở lần gọi đầu. `cutout`, `motion` chạy trong tiến trình này (giữ một model
trên GPU mỗi lúc); `separate`, `lipsync`, `desub` chạy bằng dòng lệnh của dự án gốc,
trong môi trường Python riêng do setup.sh tạo.
"""

from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("XVAI_GPU_ROOT", "/workspace/xvai"))
BIREFNET = ("ZhengPeng7/BiRefNet", "e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4")
WAN = ("Wan-AI/Wan2.2-TI2V-5B-Diffusers", "b8fff7315c768468a5333511427288870b2e9635")
SUBTITLE_TOP = 0.70   # chỉ xóa chữ ở 30% đáy khung; không đụng watermark hay logo nơi khác
_loaded: dict[str, object] = {}


def _load(name: str, factory):
    """Giữ đúng một model trên GPU: đổi dịch vụ thì bỏ model cũ."""
    if name not in _loaded:
        _unload()
        _loaded[name] = factory()
    return _loaded[name]


def _unload() -> None:
    if not _loaded:
        return
    import torch

    _loaded.clear()
    gc.collect()
    torch.cuda.empty_cache()


def _cli(args: list[str], cwd: Path | None = None, timeout: int = 3600) -> None:
    _unload()  # nhường VRAM cho tiến trình con
    # Không đưa khóa vào tiến trình của bên thứ ba.
    env = {k: v for k, v in os.environ.items() if k not in ("XVAI_AI_TOKEN", "RUNPOD_API_KEY")}
    proc = subprocess.run([str(a) for a in args], cwd=cwd, env=env, capture_output=True, text=True,
                          timeout=timeout, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{Path(str(args[0])).name} trả mã {proc.returncode}: {proc.stderr[-1500:]}")


def video_size(path: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "json", str(path)], capture_output=True, text=True, timeout=60, check=True).stdout
    stream = json.loads(out)["streams"][0]
    return int(stream["width"]), int(stream["height"])


def cutout(inputs: list[Path], params: dict, work: Path) -> Path:
    """Tách nền: BiRefNet (MIT). Ra PNG có kênh alpha."""
    import torch
    from PIL import Image, ImageOps
    from torchvision import transforms

    def factory():
        from transformers import AutoModelForImageSegmentation

        model = AutoModelForImageSegmentation.from_pretrained(BIREFNET[0], revision=BIREFNET[1],
                                                              trust_remote_code=True)
        return model.to("cuda").eval().half()

    model = _load("birefnet", factory)
    image = ImageOps.exif_transpose(Image.open(inputs[0])).convert("RGB")
    prepare = transforms.Compose([transforms.Resize((1024, 1024)), transforms.ToTensor(),
                                  transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
    with torch.no_grad():
        mask = model(prepare(image).unsqueeze(0).to("cuda").half())[-1].sigmoid().float().cpu()[0].squeeze()
    image.putalpha(transforms.ToPILImage()(mask).resize(image.size))
    out = work / "ra.png"
    image.save(out)
    return out


def motion(inputs: list[Path], params: dict, work: Path) -> Path:
    """Ảnh thành cảnh khoảng 5 giây: Wan2.2 TI2V 5B (Apache-2.0), 704×1280, 24 fps, cần 24 GB VRAM."""
    import torch
    from diffusers.utils import export_to_video
    from PIL import Image, ImageOps

    def factory():
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline

        vae = AutoencoderKLWan.from_pretrained(WAN[0], revision=WAN[1], subfolder="vae", torch_dtype=torch.float32)
        pipe = WanImageToVideoPipeline.from_pretrained(WAN[0], revision=WAN[1], vae=vae, image_encoder=None,
                                                       image_processor=None, torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
        return pipe

    pipe = _load("wan", factory)
    image = ImageOps.fit(Image.open(inputs[0]).convert("RGB"), (704, 1280))
    product = str(params.get("prompt") or "")[:200]
    frames = pipe(image=image, height=1280, width=704, num_frames=121, guidance_scale=5.0, num_inference_steps=50,
                  prompt=f"Product advertisement shot of {product}. Slow cinematic camera push-in, soft studio light, "
                         "product stays sharp and unchanged.",
                  negative_prompt="text, watermark, deformed product, blurry, flicker, extra objects").frames[0]
    out = work / "ra.mp4"
    export_to_video(frames, str(out), fps=24)
    return out


def separate(inputs: list[Path], params: dict, work: Path) -> Path:
    """Tách giọng, trả nhạc nền và tiếng động: Demucs (MIT)."""
    _cli([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", work / "demucs", inputs[0]])
    return work / "demucs" / "htdemucs" / inputs[0].stem / "no_vocals.wav"


def lipsync(inputs: list[Path], params: dict, work: Path) -> Path:
    """Nhép môi: MuseTalk 1.5. Nhận ảnh hoặc video chân dung và file giọng đọc."""
    if len(inputs) != 2:
        raise ValueError("lipsync cần ảnh hoặc video và file giọng đọc")
    repo, config = ROOT / "MuseTalk", work / "viec.json"  # JSON cũng là YAML hợp lệ
    config.write_text(json.dumps({"task_0": {"video_path": str(inputs[0]), "audio_path": str(inputs[1]),
                                             "result_name": "ra.mp4"}}), encoding="utf-8")
    _cli([ROOT / "venv-musetalk/bin/python", "-m", "scripts.inference", "--inference_config", config,
          "--result_dir", work / "ket_qua", "--unet_model_path", "models/musetalkV15/unet.pth",
          "--unet_config", "models/musetalkV15/musetalk.json", "--version", "v15", "--use_float16",
          "--ffmpeg_path", "/usr/bin"], cwd=repo)
    return work / "ket_qua" / "v15" / "ra.mp4"


def desub(inputs: list[Path], params: dict, work: Path) -> Path:
    """Xóa phụ đề cứng ở đáy khung: video-subtitle-remover, chế độ STTN.

    Không bao giờ chọn chế độ ProPainter: giấy phép phi thương mại (bối-cảnh.md)."""
    width, height = video_size(inputs[0])
    out = work / "ra.mp4"
    _cli([ROOT / "venv-vsr/bin/python", "backend/main.py", "-i", inputs[0], "-o", out, "--inpaint-mode", "sttn-auto",
          "-c", int(height * SUBTITLE_TOP), height, 0, width], cwd=ROOT / "video-subtitle-remover")
    return out


BACKENDS = {"cutout": cutout, "motion": motion, "separate": separate, "lipsync": lipsync, "desub": desub}
