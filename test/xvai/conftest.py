"""Fixture dùng chung cho test của Xưởng.

Test đánh dấu `@pytest.mark.ffmpeg` cần `ffmpeg` và `ffprobe` trên PATH; thiếu thì
bỏ qua. CI cài FFmpeg ở bước sau rồi chạy riêng các test này (`-m ffmpeg`).
"""

import shutil
import subprocess
from pathlib import Path

import pytest

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def pytest_configure(config):
    config.addinivalue_line("markers", "ffmpeg: test cần ffmpeg và ffprobe thật")


def pytest_collection_modifyitems(config, items):
    if HAS_FFMPEG:
        return
    skip = pytest.mark.skip(reason="không có ffmpeg/ffprobe trên PATH")
    for item in items:
        if "ffmpeg" in item.keywords:
            item.add_marker(skip)


def _run(args: list[str]) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


class MediaFactory:
    """Sinh clip và ảnh tổng hợp nhỏ (không vướng bản quyền) vào một thư mục."""

    def __init__(self, root: Path):
        self.root = root

    def video(self, name="clip.mp4", w=640, h=360, seconds=4.0, audio=True, rotate=None,
              source="testsrc2", rate=25) -> Path:
        out = self.root / name
        args = ["-f", "lavfi", "-i", f"{source}=size={w}x{h}:rate={rate}"]
        if audio:
            args += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]
        args += ["-t", f"{seconds}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
        args += ["-c:a", "aac", "-shortest"] if audio else ["-an"]
        if rotate is not None:
            args += ["-metadata:s:v:0", f"rotate={rotate}"]
        _run([*args, str(out)])
        if rotate is not None:
            # FFmpeg mới bỏ thẻ rotate khi ghi; dùng display_rotation khi chép lại luồng.
            tmp = self.root / f"rot_{name}"
            _run(["-display_rotation", str(rotate), "-i", str(out), "-c", "copy", str(tmp)])
            tmp.replace(out)
        return out

    def image(self, name="anh.png", w=500, h=500) -> Path:
        out = self.root / name
        _run(["-f", "lavfi", "-i", f"gradients=size={w}x{h}:seed=3", "-frames:v", "1", str(out)])
        return out

    def speech_with_gaps(self, name="noi.mp4", total=60.0, silence_ratio=0.2, cycle=6.0) -> Path:
        """Video có "tiếng nói" (sine 300 Hz) xen im lặng: mỗi chu kỳ `cycle` giây,
        phần cuối chu kỳ (silence_ratio) im lặng tuyệt đối."""
        out = self.root / name
        on = cycle * (1 - silence_ratio)
        _run([
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=30",
            "-f", "lavfi", "-i", f"aevalsrc=0.5*sin(2*PI*300*t)*lt(mod(t\\,{cycle:g})\\,{on:g}):s=48000",
            "-t", f"{total}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(out),
        ])
        return out

    def two_colors(self, name="hai_mau.mp4", seconds_each=2.0) -> Path:
        """seconds_each giây đỏ rồi seconds_each giây xanh: một mốc cắt cảnh."""
        out = self.root / name
        d = f"{seconds_each:g}"
        _run(["-f", "lavfi", "-i", f"color=red:s=320x240:r=30:d={d}",
              "-f", "lavfi", "-i", f"color=blue:s=320x240:r=30:d={d}",
              "-filter_complex", "[0][1]concat=n=2:v=1", "-c:v", "libx264", "-preset", "ultrafast",
              "-pix_fmt", "yuv420p", str(out)])
        return out

    def tone(self, name="voice.wav", seconds=5.0, freq=220) -> Path:
        out = self.root / name
        _run(["-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000", "-t", f"{seconds}", str(out)])
        return out


@pytest.fixture
def media(tmp_path) -> MediaFactory:
    return MediaFactory(tmp_path)
