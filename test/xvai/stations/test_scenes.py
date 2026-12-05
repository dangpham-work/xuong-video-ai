import shutil
import subprocess
import sys
import types

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.stations import scenes
from app.xvai.stations.scenes import detect_cuts, run_scenes, split_long


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", inputs={})


@pytest.fixture
def no_scenedetect(monkeypatch):
    monkeypatch.setitem(sys.modules, "scenedetect", None)  # import ném ImportError


def _ingest(ctx, src, kind="video", duration=4.0):
    dst = ctx.temp_dir("ingest") / src.name
    shutil.copyfile(src, dst)
    item = {"path": ctx.relpath(dst), "kind": kind, "duration": duration, "width": 320, "height": 240,
            "fps": 30.0, "has_audio": False, "source": "file", "original_name": src.name}
    ctx.data["ingest"] = {"media": [item], "rejected": []}
    return item


def flat(ranges):
    return [x for r in ranges for x in r]


@pytest.mark.parametrize(
    "ranges, expected",
    [
        ([(0, 3)], [(0, 3)]),  # vừa
        ([(0, 7)], [(0, 3.5), (3.5, 7)]),  # dài gấp đôi: chia đều
        ([(0, 8)], [(0, 8 / 3), (8 / 3, 16 / 3), (16 / 3, 8)]),  # 8 s → 3 cảnh
        ([(0, 3), (3, 3.5), (3.5, 6)], [(0, 3.5), (3.5, 6)]),  # cảnh ngắn gộp vào cảnh trước
        ([(0, 0.5), (0.5, 3)], [(0, 3)]),  # cảnh đầu ngắn: gộp vào cảnh sau
        # hai cảnh ngắn gộp dần thành 0–4 s, dài hơn 3,5 s nên lại chia đôi
        ([(0, 3), (3, 3.5), (3.5, 4)], [(0, 2), (2, 4)]),
    ],
)
def test_split_long_respects_max_and_min(ranges, expected):
    got = split_long(ranges, max_shot=3.5, min_shot=0.8)
    assert flat(got) == pytest.approx(flat(expected))
    assert all(b - a <= 3.5 + 1e-9 for a, b in got)


@pytest.mark.ffmpeg
def test_detect_cuts_on_two_color_clip(media, no_scenedetect):
    cuts, method = detect_cuts(media.two_colors())
    assert method == "scdet"
    assert len(cuts) == 1 and cuts[0] == pytest.approx(2.0, abs=0.1)


def test_falls_back_to_scdet_without_scenedetect(tmp_path, monkeypatch, no_scenedetect):
    stderr = "[scdet @ 0x1] lavfi.scd.score: 15.625, lavfi.scd.time: 2\n"
    monkeypatch.setattr(scenes.subprocess, "run",
                        lambda args, **kw: subprocess.CompletedProcess(args, 0, "", stderr))
    assert detect_cuts(tmp_path / "x.mp4") == ([2.0], "scdet")


def test_uses_pyscenedetect_when_available(tmp_path, monkeypatch):
    class T:
        def __init__(self, s):
            self.s = s

        def get_seconds(self):
            return self.s

    fake = types.ModuleType("scenedetect")
    fake.ContentDetector = lambda **kw: "det"
    fake.detect = lambda path, detector: [(T(0.0), T(1.5)), (T(1.5), T(4.0))]
    monkeypatch.setitem(sys.modules, "scenedetect", fake)
    assert detect_cuts(tmp_path / "x.mp4") == ([1.5], "pyscenedetect")


def test_falls_back_to_even_split_when_ffmpeg_fails(ctx, tmp_path, monkeypatch, no_scenedetect):
    src = tmp_path / "v.mp4"
    src.write_bytes(b"x")
    _ingest(ctx, src, duration=10.0)
    monkeypatch.setattr(scenes.subprocess, "run",
                        lambda args, **kw: subprocess.CompletedProcess(args, 1, "", "hỏng"))
    result = run_scenes(ctx, {})
    shots = ctx.data["scenes"]["shots"]
    assert result.fallback == "chia_deu"
    assert flat([(s["in"], s["out"]) for s in shots]) == pytest.approx([0, 10 / 3, 10 / 3, 20 / 3, 20 / 3, 10], abs=1e-3)
    assert all(s["crop_x"] == 0.5 and s["kind"] == "video" and s["score"] == 0 for s in shots)


def test_image_is_single_shot(ctx, tmp_path, monkeypatch):
    src = tmp_path / "anh.png"
    src.write_bytes(b"x")
    item = _ingest(ctx, src, kind="image", duration=0.0)
    monkeypatch.setattr(scenes, "detect_cuts", lambda *a, **k: pytest.fail("ảnh không cần dò cảnh"))
    run_scenes(ctx, {})
    [shot] = ctx.data["scenes"]["shots"]
    assert shot["src"] == item["path"] and shot["kind"] == "image"
    assert shot["in"] == 0 and shot["out"] == pytest.approx(scenes.load_config()["image_shot"])


@pytest.mark.ffmpeg
def test_scenes_station_scores_cut(media, ctx, no_scenedetect):
    _ingest(ctx, media.two_colors(), duration=4.0)
    result = run_scenes(ctx, {})
    shots = ctx.data["scenes"]["shots"]
    assert result.fallback == "scdet"
    assert [round(s["in"], 1) for s in shots] == [0.0, 2.0]
    assert shots[1]["score"] > 0 and shots[0]["score"] == 0
