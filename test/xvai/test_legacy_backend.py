from pathlib import Path
import json
import subprocess

import pytest

from app.config import config
from app.models.schema import VideoAspect, VideoConcatMode, VideoParams
from app.services.render_backend import LocalMoviePyBackend
from app.xvai.render import legacy_backend
from app.xvai.render.legacy_backend import FfmpegTimelineBackend, parse_srt, select_render_backend


def duration(path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def has_audio(path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return bool(json.loads(out.stdout).get("streams"))


@pytest.fixture
def app_config(monkeypatch):
    conf = dict(config.app)
    monkeypatch.setattr(config, "app", conf)
    return conf


def test_default_render_backend_is_ffmpeg(app_config):
    """T2.12 (Kế hoạch 2, mục 6 dòng 8): không ghi khóa cấu hình thì dùng bộ dựng FFmpeg."""
    app_config.pop("xvai_render_backend", None)
    assert isinstance(select_render_backend(), FfmpegTimelineBackend)


def test_select_moviepy_still_available(app_config):
    app_config["xvai_render_backend"] = "moviepy"
    assert isinstance(select_render_backend(), LocalMoviePyBackend)


def test_example_config_defaults_to_ffmpeg():
    import tomllib

    root = Path(__file__).resolve().parents[2]
    app = tomllib.loads((root / "config.example.toml").read_text(encoding="utf-8"))["app"]
    assert app["xvai_render_backend"] == "ffmpeg"


def test_select_ffmpeg(app_config):
    app_config["xvai_render_backend"] = "ffmpeg"
    assert isinstance(select_render_backend(), FfmpegTimelineBackend)


def test_select_unknown_falls_back(app_config):
    app_config["xvai_render_backend"] = "opengl"
    assert isinstance(select_render_backend(), FfmpegTimelineBackend)


def test_task_uses_selector():
    from app.services import task

    assert task.select_render_backend is legacy_backend.select_render_backend
    assert isinstance(task._render_backend, (LocalMoviePyBackend, FfmpegTimelineBackend))


def test_parse_srt(tmp_path):
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,500\nXin chào\n\n2\n00:00:01,500 --> 00:00:03,250\n"
                   "Giá 199k\nfreeship\n\n", encoding="utf-8")
    assert parse_srt(srt) == [(0.0, 1.5, "Xin chào"), (1.5, 3.25, "Giá 199k freeship")]


@pytest.mark.ffmpeg
def test_combine_videos_fills_audio_length(media, tmp_path):
    a = media.video("a.mp4", 640, 360, 2.0)
    b = media.video("b.mp4", 640, 360, 2.0, source="smptehdbars")
    voice = media.tone("voice.wav", 5.0)
    used, progress = [], []
    out = FfmpegTimelineBackend().combine_videos(
        str(tmp_path / "combined.mp4"), [str(a), str(b)], str(voice),
        video_aspect=VideoAspect.portrait, video_concat_mode=VideoConcatMode.sequential,
        max_clip_duration=3, used_video_paths=used, progress_callback=progress.append,
    )
    assert 5.0 <= duration(out) <= 5.3
    assert set(used) == {str(a), str(b)}
    assert progress and progress[-1] == 1.0


@pytest.mark.ffmpeg
def test_combine_skips_unreadable_sources(media, tmp_path):
    a = media.video("a.mp4", 640, 360, 2.0)
    bad = tmp_path / "hong.mp4"
    bad.write_bytes(b"xx")
    voice = media.tone("voice.wav", 1.5)
    out = FfmpegTimelineBackend().combine_videos(str(tmp_path / "c.mp4"), [str(bad), str(a)], str(voice))
    assert duration(out) >= 1.5


@pytest.mark.ffmpeg
def test_generate_video_burns_srt_and_mixes_bgm(media, tmp_path):
    combined = media.video("combined.mp4", 1080, 1920, 3.0, audio=False)
    voice = media.tone("voice.wav", 2.5)
    bgm = media.tone("bgm.wav", 1.0, freq=600)
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,200\nMua ngay\n\n", encoding="utf-8")
    out = tmp_path / "final.mp4"
    params = VideoParams(video_subject="x", bgm_type="random", bgm_volume=0.2)
    ok = FfmpegTimelineBackend().generate_video(str(combined), str(voice), str(srt), str(out), params,
                                                bgm_file_override=str(bgm))
    assert ok is True and has_audio(out)
    timeline = json.loads((tmp_path / "timeline_final.json").read_text("utf-8"))
    assert timeline["texts"] == [{"text": "Mua ngay", "start": 0.0, "end": 1.2, "style": "caption", "words": None}]
    assert timeline["audio"]["music"] and timeline["audio"]["music_volume"] == 0.2


@pytest.mark.ffmpeg
def test_generate_video_without_bgm_or_subtitles(media, tmp_path):
    combined = media.video("combined.mp4", 1080, 1920, 2.0, audio=False)
    voice = media.tone("voice.wav", 2.0)
    out = tmp_path / "final.mp4"
    params = VideoParams(video_subject="x", bgm_type="", subtitle_enabled=False)
    ok = FfmpegTimelineBackend().generate_video(str(combined), str(voice), "", str(out), params)
    assert ok is False and out.is_file() and has_audio(out)


@pytest.mark.ffmpeg
def test_combine_merges_tiny_tail_segment(media, tmp_path):
    # Lỗi I6: nguồn 2,03 s với max_clip_duration=2 cho đoạn 0,03 s → TimelineError.
    a = media.video("a.mp4", 640, 360, 2.03)
    voice = media.tone("voice.wav", 2.0)
    out = FfmpegTimelineBackend().combine_videos(
        str(tmp_path / "c.mp4"), [str(a)], str(voice),
        video_concat_mode=VideoConcatMode.sequential, max_clip_duration=2)
    assert duration(out) >= 2.0


@pytest.mark.ffmpeg
def test_combine_last_clip_keeps_room_for_transition(media, tmp_path):
    # Lỗi I6: clip cuối bị cắt còn 0,35 s, không đủ cho chuyển cảnh 0,3 s + 0,05 s.
    from app.models.schema import VideoTransitionMode
    a = media.video("a.mp4", 640, 360, 2.0)
    b = media.video("b.mp4", 640, 360, 2.0, source="smptehdbars")
    voice = media.tone("voice.wav", 1.93)  # cần 2,03 s → clip cuối còn 0,33 s
    out = FfmpegTimelineBackend().combine_videos(
        str(tmp_path / "c.mp4"), [str(a), str(b)], str(voice),
        video_concat_mode=VideoConcatMode.sequential, video_transition_mode=VideoTransitionMode.fade_in,
        max_clip_duration=2)
    assert duration(out) >= 1.93
