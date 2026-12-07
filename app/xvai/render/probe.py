"""Đọc thông số file media bằng ffprobe (danh sách tham số, không qua shell)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.xvai.render.command import MediaInfo


class ProbeError(RuntimeError):
    pass


def _rotation(stream: dict) -> int:
    for side in stream.get("side_data_list", []) or []:
        if "rotation" in side:
            return int(round(float(side["rotation"]))) % 360
    tag = (stream.get("tags") or {}).get("rotate")
    return int(tag) % 360 if tag else 0


def _fps(stream: dict) -> float:
    for key in ("avg_frame_rate", "r_frame_rate"):
        num, _, den = str(stream.get(key) or "0/0").partition("/")
        try:
            if float(den or 1) > 0 and float(num) > 0:
                return float(num) / float(den or 1)
        except ValueError:
            continue
    return 0.0


def probe_streams(path: Path, timeout: int = 30, require_video: bool = True) -> dict:
    """Thông số chi tiết: kích thước, độ dài, fps, codec, xoay, pix_fmt."""
    args = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise ProbeError(f"ffprobe không chạy được với {Path(path).name}: {err}") from None
    if out.returncode != 0:
        raise ProbeError(f"ffprobe không đọc được {Path(path).name}: {out.stderr.strip()[-500:]}")
    info = json.loads(out.stdout or "{}")
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None and require_video:
        raise ProbeError(f"ffprobe: {Path(path).name} không có luồng hình")
    video = video or {}
    duration = float((info.get("format") or {}).get("duration") or video.get("duration") or 0.0)
    return {
        "duration": duration,
        "width": int(video.get("width", 0)),
        "height": int(video.get("height", 0)),
        "fps": _fps(video),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name") if audio else None,
        "has_audio": audio is not None,
        "rotation": _rotation(video) if video else 0,
        "pix_fmt": video.get("pix_fmt"),
    }


def probe(path: Path, timeout: int = 30, require_video: bool = True) -> MediaInfo:
    info = probe_streams(path, timeout, require_video)
    return MediaInfo(
        duration=info["duration"],
        width=info["width"],
        height=info["height"],
        has_audio=info["has_audio"],
        rotation=info["rotation"],
    )
