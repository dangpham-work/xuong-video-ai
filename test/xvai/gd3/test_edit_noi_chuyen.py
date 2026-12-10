"""T3.2: công thức edit_noi_chuyen chạy thật bằng FFmpeg, lời chép giả lập."""

import json

import pytest

from app.xvai.pipeline import station as station_mod
from app.xvai.pipeline.runner import start_job
from app.xvai.pipeline.station import StationResult
from app.xvai.render.probe import probe_streams

pytestmark = pytest.mark.ffmpeg


def _fake_transcribe(ctx, params):
    media = ctx.data["silence_cut"]["media"][0]
    words = [{"w": w, "start": round(0.2 + i * 0.4, 2), "end": round(0.5 + i * 0.4, 2)}
             for i, w in enumerate("Xin chào mọi người hôm nay mình review áo thun".split())]
    ctx.data["transcribe"] = {"segments": [{"src": media["path"], "start": 0.2, "end": 4.5,
                                            "text": " ".join(w["w"] for w in words), "words": words}]}
    return StationResult()


def test_recipe_renders_vertical_video_with_captions(tmp_path, media, monkeypatch):
    station_mod.load_builtin_stations()
    monkeypatch.setitem(station_mod._REGISTRY, "transcribe", _fake_transcribe)
    clip = media.video("noi.mp4", w=640, h=360, seconds=8.0)
    ctx = start_job("edit_noi_chuyen", {"video": [str(clip)], "title": "Áo thun mát rượi"}, tmp_path / "jobs")
    out = ctx.resolve(ctx.data["render"]["videos"][0]["path"])
    info = probe_streams(out, timeout=60)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    tl = json.loads((ctx.job_dir / "output" / "timeline_v1.json").read_text("utf-8"))
    assert tl["audio"]["source_volume"] == 1.0
    assert tl["texts"][0]["style"] == "hook"
    assert any(t["style"] == "caption" and "review" in t["text"] for t in tl["texts"])
    assert any(c["zoom"] > 0 for c in tl["clips"])
    report = (ctx.job_dir / "output" / "bao_cao.md").read_text("utf-8")
    assert "## Thống kê" in report and "im lặng" in report
