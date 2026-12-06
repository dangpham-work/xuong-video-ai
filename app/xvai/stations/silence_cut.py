"""Trạm `silence_cut` (M1): bỏ khoảng lặng trong clip có tiếng.

Có `auto-editor` trên máy thì dùng; không có hoặc lỗi thì dò bằng bộ lọc
`silencedetect` của FFmpeg rồi giữ các đoạn có tiếng (chừa lề mỗi bên để không
cắt vào giữa từ). Ảnh và clip không tiếng giữ nguyên.
"""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import yaml
from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.render.probe import probe_streams

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "silence_cut.yaml"
_START = re.compile(r"silence_start:\s*(-?[\d.]+)")
_END = re.compile(r"silence_end:\s*(-?[\d.]+)")
MIN_PIECE = 0.05


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


def detect_silences(
    path: Path, threshold_db: float, min_silence: float, timeout: int = 600
) -> list[tuple[float, float]]:
    """Các khoảng (bắt đầu, kết thúc) im lặng; im tới hết file thì kết thúc là inf."""
    args = [
        "ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-vn",
        "-af", f"silencedetect=noise={threshold_db:g}dB:d={min_silence:g}", "-f", "null", "-",
    ]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise StationError(f"Không dò được khoảng lặng: {proc.stderr.strip()[-300:]}")
    result: list[tuple[float, float]] = []
    start = None
    for line in proc.stderr.splitlines():
        if (m := _START.search(line)) is not None:
            start = max(0.0, float(m.group(1)))
        elif (m := _END.search(line)) is not None and start is not None:
            result.append((start, float(m.group(1))))
            start = None
    if start is not None:
        result.append((start, math.inf))
    return result


def keep_ranges(
    duration: float, silences: list[tuple[float, float]], margin: float
) -> list[tuple[float, float]]:
    """Các đoạn giữ lại: bỏ phần im lặng, chừa `margin` giây phía có tiếng."""
    cuts = []
    for start, end in sorted(silences):
        cut_start = 0.0 if start <= 0 else start + margin
        cut_end = duration if end >= duration else end - margin
        if cut_end - cut_start > 1e-9:
            cuts.append((cut_start, min(cut_end, duration)))
    keep: list[tuple[float, float]] = []
    pos = 0.0
    for cut_start, cut_end in cuts:
        if cut_start - pos >= MIN_PIECE:
            keep.append((round(pos, 6), round(cut_start, 6)))
        pos = max(pos, cut_end)
    if duration - pos >= MIN_PIECE:
        keep.append((round(pos, 6), round(duration, 6)))
    return keep


def snap_to_frames(ranges: list[tuple[float, float]], fps: float) -> list[tuple[float, float]]:
    """Làm tròn mốc về ranh giới khung hình để hình và tiếng cắt dài bằng nhau."""
    # Làm tròn về khung gần nhất (nửa khung thì lên): lề lệch tối đa nửa khung.
    snapped: list[tuple[float, float]] = []
    for a, b in ranges:
        a2 = math.floor(a * fps + 0.5) / fps
        b2 = math.floor(b * fps + 0.5) / fps
        if snapped and a2 - snapped[-1][1] <= 1 / fps + 1e-9:  # hở ≤ 1 khung: gộp
            snapped[-1] = (snapped[-1][0], max(snapped[-1][1], b2))
        elif b2 > a2:
            snapped.append((a2, b2))
    return snapped


def _cut_with_ffmpeg(
    src: Path, dst: Path, ranges: list[tuple[float, float]], fps: float, timeout: int
) -> None:
    # Hình: select đọc theo luồng (không giữ khung trong RAM). Tiếng: atrim + concat,
    # vì aselect của FFmpeg 8.0.1 không bỏ khung nào.
    eps = 0.25 / fps
    expr = "+".join(f"gte(t\\,{a - eps:.4f})*lt(t\\,{b - eps:.4f})" for a, b in ranges)
    n = len(ranges)
    graph = [f"[0:v]select={expr},setpts=N/FRAME_RATE/TB[v]"]
    graph.append(f"[0:a]asplit={n}" + "".join(f"[s{k}]" for k in range(n)))
    for k, (a, b) in enumerate(ranges):
        graph.append(f"[s{k}]atrim=start={a:.6f}:end={b:.6f},asetpts=PTS-STARTPTS[a{k}]")
    graph.append("".join(f"[a{k}]" for k in range(n)) + f"concat=n={n}:v=0:a=1[a]")
    args = [
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(src),
        "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(dst),
    ]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        raise StationError(f"Không cắt được khoảng lặng của {src.name}: {proc.stderr.strip()[-300:]}")


def _auto_editor(exe: str, src: Path, dst: Path, conf: dict) -> bool:
    threshold = 10 ** (conf["threshold_db"] / 20)
    args = [
        exe, str(src), "--edit", f"audio:threshold={threshold:.4f}",
        "--margin", f"{conf['margin']:g}s", "--no-open", "-o", str(dst),
    ]
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=conf["timeout"], check=False)
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0 and dst.is_file()


def run_silence_cut(ctx: JobContext, params: dict) -> StationResult:
    conf = load_config() | {k: v for k, v in params.items() if k in ("threshold_db", "min_silence", "margin")}
    log = logger.bind(job_id=ctx.job_id, station="silence_cut")
    exe = shutil.which("auto-editor")
    method = "auto-editor" if exe else "silencedetect"
    notes: list[str] = []
    out_media: list[dict] = []
    saved = 0.0
    work = ctx.temp_dir("silence_cut")

    for i, item in enumerate(current_media(ctx)):
        if item.get("kind") != "video" or not item.get("has_audio"):
            out_media.append(item)
            continue
        src = ctx.resolve(item["path"])
        dst = work / f"cut_{i:02d}.mp4"
        done = False
        if exe:
            done = _auto_editor(exe, src, dst, conf)
            if not done:
                method = "silencedetect"
                notes.append(f"auto-editor lỗi với {item['original_name']}, dùng silencedetect")
        if not done:
            fps = item.get("fps") or 30.0
            ranges = snap_to_frames(keep_ranges(
                item["duration"],
                detect_silences(src, conf["threshold_db"], conf["min_silence"], conf["timeout"]),
                conf["margin"],
            ), fps)
            if not ranges or item["duration"] - sum(b - a for a, b in ranges) < conf["min_saved"]:
                out_media.append(item)
                continue
            _cut_with_ffmpeg(src, dst, ranges, fps, conf["timeout"])
        new_duration = round(probe_streams(dst, timeout=60)["duration"], 3)
        saved += max(0.0, item["duration"] - new_duration)
        out_media.append(item | {"path": ctx.relpath(dst), "duration": new_duration})

    ctx.data["silence_cut"] = {"media": out_media, "saved_seconds": round(saved, 3), "method": method}
    log.info("bỏ {:.2f} giây im lặng ({})", saved, method)
    return StationResult(fallback=None if method == "auto-editor" else "silencedetect", notes=notes)


station("silence_cut")(run_silence_cut)
