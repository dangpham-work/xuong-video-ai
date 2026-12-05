import math
import shutil
import subprocess

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.render.probe import probe_streams
from app.xvai.stations import silence_cut
from app.xvai.stations.silence_cut import detect_silences, keep_ranges, run_silence_cut


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", inputs={})


def _ingest(ctx, src, has_audio=True, kind="video", duration=None):
    dst = ctx.temp_dir("ingest") / src.name
    shutil.copyfile(src, dst)
    item = {"path": ctx.relpath(dst), "kind": kind, "duration": duration or 0.0, "width": 320,
            "height": 240, "fps": 30.0, "has_audio": has_audio, "source": "file", "original_name": src.name}
    ctx.data["ingest"] = {"media": [item], "rejected": []}
    return item


@pytest.mark.parametrize(
    "silences, expected",
    [
        ([(2.0, 4.0)], [(0.0, 2.15), (3.85, 10.0)]),  # lề 0,15 s mỗi bên
        ([(0.0, 1.0)], [(0.85, 10.0)]),  # im lặng ở đầu: chỉ chừa lề phía có tiếng
        ([(5.0, 5.2)], [(0.0, 10.0)]),  # ngắn hơn hai lề: giữ nguyên
        # 0,1 s tiếng giữa hai khoảng lặng vẫn giữ (kèm lề); im tới hết file
        ([(1.0, 2.0), (2.1, 3.0), (8.0, math.inf)], [(0.0, 1.15), (1.85, 2.25), (2.85, 8.15)]),
        ([(1.0, 3.0), (2.0, 4.0)], [(0.0, 1.15), (3.85, 10.0)]),  # khoảng lặng chồng nhau thì gộp
        ([], [(0.0, 10.0)]),
    ],
)
def test_keep_ranges_applies_margin_and_merges(silences, expected):
    got = keep_ranges(10.0, silences, 0.15)
    assert got == pytest.approx(expected)


@pytest.mark.ffmpeg
def test_detect_silences_on_sample(media):
    src = media.speech_with_gaps(total=12.0)
    found = detect_silences(src, threshold_db=-35, min_silence=0.4)
    assert len(found) == 2
    assert found[0][0] == pytest.approx(4.8, abs=0.05) and found[0][1] == pytest.approx(6.0, abs=0.05)
    assert found[1][0] == pytest.approx(10.8, abs=0.05)


@pytest.mark.ffmpeg
def test_cut_saves_at_least_15_percent(media, ctx, monkeypatch):
    monkeypatch.setattr(silence_cut.shutil, "which", lambda name: None)
    _ingest(ctx, media.speech_with_gaps(total=60.0), duration=60.0)
    result = run_silence_cut(ctx, {})
    data = ctx.data["silence_cut"]
    assert data["saved_seconds"] >= 9.0
    assert data["method"] == "silencedetect" and result.fallback == "silencedetect"
    out = data["media"][0]
    assert out["path"].startswith("workspace_temp/silence_cut/")
    info = probe_streams(ctx.resolve(out["path"]))
    assert info["duration"] <= 51.0 and info["has_audio"]
    assert out["duration"] == pytest.approx(info["duration"], abs=0.01)
    # hình và tiếng phải dài bằng nhau (không lệch tiếng sau mỗi lần cắt)
    streams = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0",
         str(ctx.resolve(out["path"]))], capture_output=True, text=True, check=True).stdout.split()
    lengths = {kind: float(sec) for kind, sec in (line.split(",") for line in streams)}
    assert lengths["audio"] == pytest.approx(lengths["video"], abs=0.05)


def test_snap_ranges_to_frames():
    from app.xvai.stations.silence_cut import snap_to_frames
    got = [x for r in snap_to_frames([(0.0, 4.95), (5.85, 10.96), (12.0, 12.01)], 30) for x in r]
    # gần nhất, nửa khung làm tròn lên; đoạn ngắn hơn nửa khung bị bỏ
    assert got == pytest.approx([0.0, 149 / 30, 176 / 30, 329 / 30], abs=1e-6)


def test_snap_merges_touching_ranges():
    from app.xvai.stations.silence_cut import snap_to_frames
    got = [x for r in snap_to_frames([(0.0, 1.01), (1.02, 2.0)], 30) for x in r]
    assert got == pytest.approx([0.0, 2.0], abs=1e-6)


def test_no_audio_clip_unchanged(ctx, tmp_path, monkeypatch):
    src = tmp_path / "cam.mp4"
    src.write_bytes(b"x")
    item = _ingest(ctx, src, has_audio=False, duration=5.0)
    monkeypatch.setattr(silence_cut, "detect_silences", lambda *a, **k: pytest.fail("không được dò"))
    run_silence_cut(ctx, {})
    assert ctx.data["silence_cut"]["media"] == [item]
    assert ctx.data["silence_cut"]["saved_seconds"] == 0


def test_image_unchanged(ctx, tmp_path):
    src = tmp_path / "anh.png"
    src.write_bytes(b"x")
    item = _ingest(ctx, src, has_audio=False, kind="image")
    run_silence_cut(ctx, {})
    assert ctx.data["silence_cut"]["media"] == [item]


def test_uses_auto_editor_when_available(ctx, tmp_path, monkeypatch):
    src = tmp_path / "noi.mp4"
    src.write_bytes(b"x")
    _ingest(ctx, src, duration=20.0)
    calls = []

    def fake_run(args, **kw):
        calls.append(args)
        out = args[args.index("-o") + 1]
        open(out, "wb").write(b"y")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(silence_cut.shutil, "which", lambda name: "/usr/bin/auto-editor")
    monkeypatch.setattr(silence_cut.subprocess, "run", fake_run)
    monkeypatch.setattr(silence_cut, "probe_streams", lambda p, **k: {"duration": 16.0, "has_audio": True})
    result = run_silence_cut(ctx, {})
    args = calls[0]
    assert args[0] == "/usr/bin/auto-editor" and "--margin" in args
    assert args[args.index("--margin") + 1] == "0.15s"
    assert ctx.data["silence_cut"]["method"] == "auto-editor" and result.fallback is None
    assert ctx.data["silence_cut"]["saved_seconds"] == pytest.approx(4.0)


def test_auto_editor_failure_falls_back(ctx, tmp_path, monkeypatch):
    src = tmp_path / "noi.mp4"
    src.write_bytes(b"x")
    item = _ingest(ctx, src, duration=20.0)
    monkeypatch.setattr(silence_cut.shutil, "which", lambda name: "/usr/bin/auto-editor")
    monkeypatch.setattr(silence_cut.subprocess, "run",
                        lambda args, **kw: subprocess.CompletedProcess(args, 1, "", "lỗi"))
    monkeypatch.setattr(silence_cut, "detect_silences", lambda *a, **k: [])
    result = run_silence_cut(ctx, {})
    assert result.fallback == "silencedetect"
    assert ctx.data["silence_cut"]["media"] == [item]  # không có im lặng: giữ nguyên


def test_current_media_prefers_latest_station(ctx):
    ctx.data["ingest"] = {"media": [{"path": "a"}]}
    assert current_media(ctx) == [{"path": "a"}]
    ctx.data["silence_cut"] = {"media": [{"path": "b"}]}
    assert current_media(ctx) == [{"path": "b"}]


def test_current_media_empty_without_ingest(ctx):
    assert current_media(ctx) == []
