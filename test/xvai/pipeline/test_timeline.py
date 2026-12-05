import json
from pathlib import Path

import pytest

from app.xvai.pipeline.timeline import (
    SCHEMA_PATH,
    Timeline,
    TimelineError,
    dump_timeline,
    load_timeline,
    timeline_duration,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def sample() -> dict:
    return json.loads((DATA / "timeline_mau.json").read_text("utf-8"))


def clip(src="a.mp4", start=0.0, end=2.0, **kw):
    return {"src": src, "in": start, "out": end, **kw}


def test_sample_from_spec_is_valid():
    t = load_timeline(DATA / "timeline_mau.json")
    assert t.canvas.width == 1080
    assert t.clips[0].in_ == 2.0
    assert t.texts[1].words[0].w == "Đây"
    assert t.audio.loudness_lufs == -14


def test_defaults_applied():
    t = load_timeline({"version": 1, "clips": [clip()]})
    c = t.clips[0]
    assert (t.canvas.width, t.canvas.height, t.canvas.fps) == (1080, 1920, 30)
    assert (c.fit, c.crop_x, c.zoom, c.transition, c.layout) == ("cover", 0.5, 0.0, "none", "full")
    assert t.audio.music_volume == 0.15 and t.audio.source_volume == 0.0


@pytest.mark.parametrize(
    "patch, field",
    [
        ({"clips": []}, "clips"),
        ({"clips": [clip("../x.mp4")]}, "src"),
        ({"clips": [clip("/abs.mp4")]}, "src"),
        ({"clips": [clip(start=3, end=2)]}, "out"),
        ({"clips": [clip(fit="stretch")]}, "fit"),
        ({"clips": [clip(crop_x=1.5)]}, "crop_x"),
        ({"canvas": {"width": 1081, "height": 1920, "fps": 30}}, "width"),
        ({"canvas": {"width": 1080, "height": 1920, "fps": 29}}, "fps"),
        ({"texts": [{"text": "x", "start": 0, "end": 1, "style": "neon"}]}, "style"),
        ({"texts": [{"text": "  ", "start": 0, "end": 1, "style": "hook"}]}, "text"),
        ({"version": 2}, "version"),
        ({"bat_ky": 1}, "bat_ky"),
    ],
)
def test_invalid_timeline_rejected(patch, field):
    with pytest.raises(TimelineError, match=field):
        load_timeline(sample() | patch)


def test_words_must_sit_inside_line():
    data = sample()
    data["texts"][1]["words"][-1]["end"] = 9.0
    with pytest.raises(TimelineError, match="words"):
        load_timeline(data)


def test_words_only_for_caption():
    data = sample()
    data["texts"][0]["words"] = [{"w": "Đừng", "start": 0.0, "end": 0.3}]
    with pytest.raises(TimelineError, match="words"):
        load_timeline(data)


def test_split_layout_requires_src_b():
    with pytest.raises(TimelineError, match="src_b"):
        load_timeline({"version": 1, "clips": [clip(layout="split")]})


def test_split_layout_lengths_must_match():
    bad = clip(layout="split", src_b="b.mp4", in_b=0.0, out_b=3.0)
    with pytest.raises(TimelineError, match="out_b"):
        load_timeline({"version": 1, "clips": [bad]})
    ok = clip(layout="split", src_b="b.mp4", in_b=1.0, out_b=3.0)
    assert load_timeline({"version": 1, "clips": [ok]}).clips[0].src_b == "b.mp4"


def test_text_is_nfc():
    data = {"version": 1, "clips": [clip()], "texts": [
        {"text": "Giá tốt", "start": 0, "end": 1, "style": "hook"}]}
    assert load_timeline(data).texts[0].text == "Giá tốt"


def test_duration_subtracts_transitions():
    clips = [clip(transition="fade"), clip(transition="fade"), clip()]
    t = load_timeline({"version": 1, "clips": clips})
    # 3 clip × 2 s, hai lần fade 0,3 s (chuyển cảnh của clip cuối không dùng)
    assert timeline_duration(t) == pytest.approx(5.4)


def test_dump_uses_alias_and_roundtrips(tmp_path):
    t = load_timeline(DATA / "timeline_mau.json")
    out = tmp_path / "t.json"
    dump_timeline(t, out)
    raw = out.read_text("utf-8")
    assert '"in": 2.0' in raw and "Đây" in raw
    assert load_timeline(out) == t


def test_committed_schema_matches_model():
    committed = json.loads(SCHEMA_PATH.read_text("utf-8"))
    assert committed == Timeline.model_json_schema(by_alias=True)


def test_clip_must_outlast_its_transitions():
    # clip giữa dài 0,5 s nhưng bị chồng 0,3 s ở đầu và 0,3 s ở cuối
    clips = [clip(transition="fade"), clip(start=0, end=0.5, transition="fade"), clip()]
    with pytest.raises(TimelineError, match="chuyển cảnh"):
        load_timeline({"version": 1, "clips": clips})
