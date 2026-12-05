"""Sinh bộ mẫu nhỏ cho smoke test: 3 clip dọc 5 giây và 2 ảnh, toàn bộ là hình tổng hợp
của FFmpeg (không vướng bản quyền). Chạy: uv run python scripts/xvai/make_samples.py"""

import subprocess
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[2] / "test" / "resources" / "xvai"

CLIPS = {
    "clip-1.mp4": "testsrc2=size=1080x1920:rate=25",
    "clip-2.mp4": "smptehdbars=size=1080x1920:rate=25",
    "clip-3.mp4": "mandelbrot=size=1080x1920:rate=25",
}
IMAGES = {
    "anh-1.png": "gradients=size=1080x1920:seed=1",
    "anh-2.png": "gradients=size=1080x1920:seed=2",
}


def run(args: list[str]) -> None:
    subprocess.run(args, check=True, capture_output=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, source in CLIPS.items():
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", source, "-t", "5",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "38",
             "-pix_fmt", "yuv420p", "-an", str(OUT_DIR / name)])
    for name, source in IMAGES.items():
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", source, "-frames:v", "1",
             str(OUT_DIR / name)])
    for path in sorted(OUT_DIR.iterdir()):
        print(f"{path.name}\t{path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
