"""Chạy bộ dựng: Timeline → subtitles.ass + timeline.json + MP4.

Lệnh FFmpeg do `command.build_ffmpeg_args` dựng; ở đây chỉ đọc thông số nguồn,
chọn bộ mã hóa, ghi file kèm theo và chạy lệnh. FFmpeg lỗi thì ném `RenderError`
kèm nguyên lệnh và phần cuối stderr để tái hiện trên máy.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from app.xvai.pipeline.timeline import Timeline, dump_timeline
from app.xvai.render.ass import write_ass
from app.xvai.render.command import ENCODER_ARGS, MediaInfo, build_render_plan
from app.xvai.render.probe import ProbeError, probe

DEFAULT_ENCODER = "libx264"
_ENCODER_OK: dict[str, bool] = {}


class RenderError(RuntimeError):
    pass


@dataclass
class RenderResult:
    video: Path
    ass: Path | None
    timeline: Path
    encoder: str
    seconds: float


def _configured_codec() -> str:
    try:
        from app.config import config

        return str(config.app.get("video_codec", "") or DEFAULT_ENCODER)
    except Exception:  # cấu hình hỏng không được làm hỏng việc dựng
        return DEFAULT_ENCODER


def pick_encoder(preferred: str | None = None) -> str:
    """Chọn bộ mã hóa; bộ mã hóa phần cứng không chạy được thì lùi về libx264."""
    name = preferred or _configured_codec()
    if name not in ENCODER_ARGS:
        logger.warning("bộ mã hóa {!r} chưa hỗ trợ trong bộ dựng FFmpeg, dùng {}", name, DEFAULT_ENCODER)
        return DEFAULT_ENCODER
    if name == DEFAULT_ENCODER:
        return name
    if name not in _ENCODER_OK:
        args = [
            "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1",
            "-frames:v", "1", "-c:v", name, "-f", "null", "-",
        ]
        try:
            ok = subprocess.run(args, capture_output=True, text=True, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        _ENCODER_OK[name] = ok
    if not _ENCODER_OK[name]:
        logger.warning("bộ mã hóa {} không chạy được trên máy này, lùi về {}", name, DEFAULT_ENCODER)
        return DEFAULT_ENCODER
    return name


def _collect_media(t: Timeline, base: Path) -> dict[str, MediaInfo]:
    media: dict[str, MediaInfo] = {}
    sources = [s for c in t.clips for s in (c.src, c.src_b) if s]
    for extra in (t.audio.voice, t.audio.music):
        if extra and not (base / extra).is_file():
            raise RenderError(f"Không tìm thấy file âm thanh: {extra}")
    if t.brand is not None and t.brand.logo and not (base / t.brand.logo).is_file():
        raise RenderError(f"Không tìm thấy logo: {t.brand.logo}")
    for src in sources:
        if src in media:
            continue
        path = base / src
        if not path.is_file():
            raise RenderError(f"Không tìm thấy nguồn: {src}")
        try:
            media[src] = probe(path)
        except ProbeError as err:
            raise RenderError(str(err)) from None
    return media


def render_timeline(
    t: Timeline,
    base_dir: Path,
    out_path: Path,
    encoder: str | None = None,
    timeout: int = 900,
) -> RenderResult:
    base = Path(base_dir)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stem = out_path.stem
    timeline_path = out_path.parent / f"timeline_{stem}.json"
    ass_path = out_path.parent / f"subtitles_{stem}.ass" if t.texts else None

    media = _collect_media(t, base)
    chosen = pick_encoder(encoder)
    dump_timeline(t, timeline_path)
    if ass_path is not None:
        write_ass(t, ass_path)
    work_dir = out_path.parent / f".render_{stem}"
    shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True)
    plan = build_render_plan(t, base, media, ass_path, out_path, chosen, work_dir)

    started = time.monotonic()
    deadline = started + timeout
    try:
        for args in [*plan.clip_cmds, *plan.transition_cmds]:
            _run(args, deadline, timeout)
        plan.concat_path.write_text(plan.concat_list, encoding="utf-8")
        if plan.audio_concat_path is not None:
            plan.audio_concat_path.write_text(plan.audio_concat_list, encoding="utf-8")
        _run(plan.audio_cmd, deadline, timeout)
        _run(plan.final_cmd, deadline, timeout)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    seconds = round(time.monotonic() - started, 2)
    logger.info("dựng xong {} trong {} giây (encoder {})", out_path.name, seconds, chosen)
    return RenderResult(video=out_path, ass=ass_path, timeline=timeline_path, encoder=chosen, seconds=seconds)


def _run(args: list[str], deadline: float, timeout: int) -> None:
    remaining = max(1.0, deadline - time.monotonic())
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=remaining, check=False)
    except subprocess.TimeoutExpired:
        raise RenderError(f"ffmpeg chạy quá {timeout} giây.\nLệnh: {shlex.join(args)}") from None
    if proc.returncode != 0:
        raise RenderError(
            f"ffmpeg lỗi (mã {proc.returncode}).\nLệnh: {shlex.join(args)}\n"
            f"stderr:\n{proc.stderr[-4000:]}"
        )
