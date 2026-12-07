"""Cho luồng cũ của repo gốc (`task.py`) dùng bộ dựng FFmpeg qua `RenderBackend`.

Chọn bằng `xvai_render_backend` trong `config.toml`: "ffmpeg" (mặc định từ GĐ2,
T2.12) hoặc "moviepy" (bộ dựng của repo gốc, giữ tới khi Đăng quyết xóa). Bản FFmpeg dựng một Timeline từ tham số của
luồng cũ rồi gọi bộ dựng; phụ đề lấy chữ từ SRT, kiểu chữ theo
`config/xvai/ass_styles.yaml` (vị trí, màu, font của luồng cũ chưa được dùng).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from loguru import logger

from app.config import config
from app.models.schema import (
    VideoAspect,
    VideoConcatMode,
    VideoFitMode,
    VideoParams,
    VideoTransitionMode,
)
from app.services import video as legacy_video
from app.services.render_backend import LocalMoviePyBackend, RenderBackend
from app.xvai.pipeline.timeline import load_timeline
from app.xvai.render.probe import ProbeError, probe
from app.xvai.render.runner import render_timeline

ROOT = Path("/")
_SRT_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def select_render_backend() -> RenderBackend:
    name = str(config.app.get("xvai_render_backend", "ffmpeg") or "ffmpeg").strip().lower()
    if name == "moviepy":
        logger.info("render backend: moviepy")
        return LocalMoviePyBackend()
    if name != "ffmpeg":
        logger.warning("xvai_render_backend={!r} không hợp lệ, dùng ffmpeg", name)
    logger.info("render backend: ffmpeg")
    return FfmpegTimelineBackend()


def _rel(path: str | Path) -> str:
    """Đường dẫn tuyệt đối → tương đối với `/`, để Timeline giữ luật không có `..`."""
    return Path(path).resolve().relative_to(ROOT).as_posix()


def parse_srt(path: str | Path) -> list[tuple[float, float, str]]:
    cues = []
    blocks = re.split(r"\n\s*\n", Path(path).read_text("utf-8-sig").replace("\r\n", "\n"))
    for block in blocks:
        lines = [line.strip() for line in block.strip().splitlines()]
        for i, line in enumerate(lines):
            m = _SRT_TIME.search(line)
            if not m:
                continue
            g = [int(x) for x in m.groups()]
            start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
            end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
            text = " ".join(x for x in lines[i + 1 :] if x)
            if text and end > start:
                cues.append((round(start, 3), round(end, 3), text))
            break
    return cues


class FfmpegTimelineBackend:
    """Cài `RenderBackend` bằng Timeline JSON và bộ dựng FFmpeg."""

    def combine_videos(
        self,
        combined_video_path: str,
        video_paths: list[str],
        audio_file: str,
        video_aspect: VideoAspect = VideoAspect.portrait,
        video_concat_mode: VideoConcatMode = VideoConcatMode.random,
        video_transition_mode: VideoTransitionMode = None,
        max_clip_duration: int = 5,
        threads: int = 2,
        clip_speed: float = 1.0,
        video_fit_mode: VideoFitMode = VideoFitMode.cover,
        source_usage: dict[str, int] | None = None,
        source_groups: dict[str, str] | None = None,
        used_video_paths: list[str] | None = None,
        progress_callback: Callable[[float], None] | None = None,
    ) -> str:
        if progress_callback:
            progress_callback(0.0)
        if clip_speed not in (None, 1, 1.0):
            logger.warning("bộ dựng FFmpeg chưa hỗ trợ clip_speed={}, dùng 1.0", clip_speed)
        concat_mode = VideoConcatMode(video_concat_mode or VideoConcatMode.random)
        audio_duration = probe(Path(audio_file), require_video=False).duration
        required = legacy_video._get_required_video_duration(audio_duration)

        transition = "none" if getattr(video_transition_mode, "value", video_transition_mode) in (None, "") else "fade"
        fit = "blur" if VideoFitMode(video_fit_mode) == VideoFitMode.contain else "cover"
        overlap = 0.3 if transition != "none" else 0.0
        # Timeline đòi mỗi clip dài hơn chuyển cảnh hai đầu + 0,05 s: đoạn ngắn hơn
        # min_seg được gộp vào đoạn trước (nguồn ngắn hơn min_seg thì bỏ).
        min_seg = 2 * overlap + 0.1

        items = []
        for path in video_paths:
            try:
                info = probe(Path(path))
            except ProbeError as err:
                logger.warning("bỏ nguồn không đọc được: {} ({})", path, err)
                continue
            if info.duration < min_seg:
                continue
            start = 0.0
            while start < info.duration:
                end = min(start + max_clip_duration, info.duration)
                if info.duration - end < min_seg:
                    end = info.duration
                items.append(
                    legacy_video.SubClippedVideoClip(
                        file_path=path, start_time=start, end_time=end,
                        width=info.width, height=info.height, duration=end - start, source_file_path=path,
                    )
                )
                start = end
        if not items:
            raise ValueError("Không có clip nào đọc được để ghép")
        kwargs = {"source_usage": source_usage, "source_groups": source_groups} if source_usage is not None else {}
        ordered = legacy_video._prioritize_unique_source_clips(items, concat_mode, **kwargs)

        clips: list[dict] = []
        total, i = 0.0, 0
        while total < required:
            item = ordered[i % len(ordered)]
            length = item.end_time - item.start_time
            clips.append({"src": _rel(item.file_path), "in": item.start_time, "out": item.end_time,
                          "fit": fit, "transition": transition})
            total += length - (overlap if clips[:-1] else 0.0)
            if used_video_paths is not None:
                used_video_paths.append(item.source_file_path)
            i += 1
        last = clips[-1]
        last["transition"] = "none"
        excess = total - required
        head = overlap if len(clips) > 1 else 0.0
        last["out"] = max(last["in"] + max(0.2, head + 0.06), last["out"] - excess)

        width, height = VideoAspect(video_aspect).to_resolution()
        timeline = load_timeline({"version": 1, "canvas": {"width": width, "height": height, "fps": 30},
                                  "clips": clips, "metadata": {"source": "legacy_combine"}})
        render_timeline(timeline, ROOT, Path(combined_video_path))
        if progress_callback:
            progress_callback(1.0)
        return combined_video_path

    def generate_video(
        self,
        video_path: str,
        audio_path: str,
        subtitle_path: str,
        output_file: str,
        params: VideoParams,
        bgm_file_override: str | None = None,
    ) -> bool:
        info = probe(Path(video_path))
        width, height = info.width - info.width % 2, info.height - info.height % 2
        texts = []
        if getattr(params, "subtitle_enabled", True) and subtitle_path and Path(subtitle_path).is_file():
            for start, end, text in parse_srt(subtitle_path):
                if start < info.duration:
                    texts.append({"text": text, "start": start, "end": min(end, info.duration), "style": "caption"})
        bgm = bgm_file_override or legacy_video.get_bgm_file(
            bgm_type=params.bgm_type or "", bgm_file=params.bgm_file or ""
        )
        audio: dict = {"voice": _rel(audio_path), "source_volume": 0.0}
        if bgm and Path(bgm).is_file():
            audio |= {"music": _rel(bgm), "music_volume": float(params.bgm_volume or 0.0)}
        timeline = load_timeline({
            "version": 1, "canvas": {"width": width, "height": height, "fps": 30},
            "clips": [{"src": _rel(video_path), "in": 0, "out": info.duration, "fit": "cover"}],
            "audio": audio, "texts": texts, "metadata": {"source": "legacy_generate"},
        })
        render_timeline(timeline, ROOT, Path(output_file))
        return "music" in audio
