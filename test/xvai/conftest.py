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

    def tone(self, name="voice.wav", seconds=5.0, freq=220) -> Path:
        out = self.root / name
        _run(["-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000", "-t", f"{seconds}", str(out)])
        return out


@pytest.fixture
def media(tmp_path) -> MediaFactory:
    return MediaFactory(tmp_path)
