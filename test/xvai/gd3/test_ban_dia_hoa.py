"""T3.6 (M10): bản địa hóa video có quyền dùng."""

import json

import pytest

from app.xvai.pipeline import station as station_mod
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.recipe import RecipeInputError, load_recipe, validate_inputs
from app.xvai.pipeline.runner import start_job
from app.xvai.pipeline.station import StationError, StationResult
from app.xvai.stations import localize, script

from .conftest import stream_info

LINES = [(0.5, 3.0, "This shirt is cool"), (3.2, 5.5, "Only today"), (6.0, 9.0, "Buy it now")]


def _ctx(tmp_path, language="en"):
    c = JobContext.create(tmp_path, {})
    c.data["ingest"] = {"media": [{"path": "v.mp4", "kind": "video", "duration": 10.0, "width": 1080, "height": 1920}]}
    c.data["transcribe"] = {"language": language, "segments": [
        {"src": "v.mp4", "start": a, "end": b, "text": t, "words": []} for a, b, t in LINES]}
    return c


def test_rights_checkbox_required():
    with pytest.raises(RecipeInputError) as err:
        validate_inputs(load_recipe("ban_dia_hoa_video"), {"video": ["a.mp4"]})
    assert "rights" in err.value.errors


def test_recipe_has_no_remix_or_watermark_option():
    text = " ".join(i.key + i.label for i in load_recipe("ban_dia_hoa_video").inputs).lower()
    assert "watermark" not in text and "remix" not in text and "trùng lặp" not in text


def test_translate_needs_rights_and_llm(tmp_path, monkeypatch):
    with pytest.raises(StationError, match="quyền"):
        localize.run_translate(_ctx(tmp_path), {"rights": False})
    monkeypatch.setattr(script, "llm_configured", lambda: False)
    with pytest.raises(StationError, match="LLM"):
        localize.run_translate(_ctx(tmp_path), {"rights": True})


def test_translate_retries_wrong_count_then_fails_clearly(tmp_path, monkeypatch):
    replies = iter([json.dumps({"lines": ["một"]}), json.dumps({"lines": ["Áo mát", "Chỉ hôm nay", "Mua ngay"]})])
    monkeypatch.setattr(script, "llm_configured", lambda: True)
    monkeypatch.setattr(script, "_call_llm", lambda p: next(replies))
    c = _ctx(tmp_path)
    localize.run_translate(c, {"rights": True})
    assert [x["text"] for x in c.data["translate"]["lines"]] == ["Áo mát", "Chỉ hôm nay", "Mua ngay"]
    assert len(c.data["cost"]["items"]) == 2
    monkeypatch.setattr(script, "_call_llm", lambda p: "{}")
    with pytest.raises(StationError, match="Dịch lời"):
        localize.run_translate(_ctx(tmp_path), {"rights": True})


def test_vietnamese_source_keeps_text(tmp_path):
    c = _ctx(tmp_path, language="vi")
    localize.run_translate(c, {"rights": True})
    assert c.data["translate"]["lines"][0]["text"] == "This shirt is cool"


def _run(tmp_path, media, monkeypatch, last="Mua ngay nhé", **extra):
    station_mod.load_builtin_stations()

    def fake(ctx, params):
        assert params["language"] == "auto"
        src = ctx.data["ingest"]["media"][0]["path"]
        ctx.data["transcribe"] = {"language": "en", "segments": [
            {"src": src, "start": a, "end": b, "text": t, "words": []} for a, b, t in LINES]}
        return StationResult()

    monkeypatch.setitem(station_mod._REGISTRY, "transcribe", fake)
    monkeypatch.setattr(script, "llm_configured", lambda: True)
    monkeypatch.setattr(script, "_call_llm", lambda p: json.dumps({"lines": ["Áo này mát lắm", "Chỉ hôm nay", last]}))
    clip = media.video("en.mp4", 640, 360, 10.0)
    return start_job("ban_dia_hoa_video", {"video": [str(clip)], "rights": True} | extra, tmp_path / "jobs")


@pytest.mark.ffmpeg
def test_end_to_end_cpu_fallback(tmp_path, media, fake_voice, no_services, monkeypatch):
    ctx = _run(tmp_path, media, monkeypatch, remove_subtitle=True)
    assert ctx.stations["separate_audio"].fallback == "tieng_goc_nho"
    assert ctx.stations["desub"].fallback == "giu_chu_cu"
    info = stream_info(ctx.resolve(ctx.data["render"]["videos"][0]["path"]))
    assert (info["width"], info["height"]) == (1080, 1920) and info["duration"] == pytest.approx(10, abs=0.2)
    tl = json.loads((ctx.job_dir / "output" / "timeline_v1.json").read_text("utf-8"))
    assert tl["clips"][0]["fit"] == "blur" and tl["audio"]["source_volume"] == pytest.approx(0.12)
    assert any("mát" in t["text"] for t in tl["texts"] if t["style"] == "caption")


@pytest.mark.ffmpeg
def test_separated_background_and_long_line_flag(tmp_path, media, fake_voice, fake_service, monkeypatch):
    fake_service("separate", media.video("nen.mp4", 64, 64, 10.0))
    ctx = _run(tmp_path, media, monkeypatch, last="Mua ngay " * 20)
    tl = json.loads((ctx.job_dir / "output" / "timeline_v1.json").read_text("utf-8"))
    assert tl["audio"]["music"].endswith("nen.wav") and tl["audio"]["source_volume"] == 0
    assert ctx.data["dub"]["long_lines"] == [3]
    assert ctx.stations["dub"].fallback == "cau_dai"
