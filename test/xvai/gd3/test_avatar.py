"""T3.5 (M11): avatar bán hàng; xác nhận đồng ý bắt buộc, nhãn AI luôn bật."""

import json

import pytest

from app.xvai.pipeline.recipe import RecipeInputError, load_recipe, validate_inputs
from app.xvai.pipeline.runner import start_job

from .conftest import stream_info

BASE = {"product_name": "Son dưỡng", "price": "99k", "highlights": "mềm môi\nlâu trôi\nkhông chì", "duration": 12}


def test_consent_checkbox_must_be_ticked():
    r = load_recipe("avatar_ban_hang")
    raw = BASE | {"portrait": ["a.png"], "clips": ["b.png"]}
    for value in ({}, {"consent": False}, {"consent": "false"}):
        with pytest.raises(RecipeInputError) as err:
            validate_inputs(r, raw | value)
        assert "consent" in err.value.errors
    assert validate_inputs(r, raw | {"consent": True})["consent"] is True


def _run(media, tmp_path):
    return start_job("avatar_ban_hang", BASE | {"portrait": [str(media.image("mat.png", 600, 800))],
                                                "clips": [str(media.image("sp.png"))], "consent": True},
                     tmp_path / "jobs")


def _check(ctx):
    info = stream_info(ctx.resolve(ctx.data["render"]["videos"][0]["path"]))
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    tl = json.loads((ctx.job_dir / "output" / "timeline_v1.json").read_text("utf-8"))
    assert any(t["style"] == "label" for t in tl["texts"]) and tl["metadata"]["ai_disclosure"]
    assert json.loads((ctx.job_dir / "output" / "metadata.json").read_text("utf-8"))["ai_label"] is True
    total = sum(c["out"] - c["in"] for c in tl["clips"])
    assert total == pytest.approx(ctx.data["tts"]["variants"][0]["duration"] + 0.5, abs=0.05)
    assert len({c["src"] for c in tl["clips"]}) == 2  # có cả nhân vật và sản phẩm
    return tl


@pytest.mark.ffmpeg
def test_fallback_without_lipsync_service(media, tmp_path, fake_voice, no_services):
    ctx = _run(media, tmp_path)
    assert ctx.stations["lipsync"].fallback == "anh_tinh"
    _check(ctx)


@pytest.mark.ffmpeg
def test_lipsync_clips_follow_voice_time(media, tmp_path, fake_voice, fake_service):
    calls = fake_service("lipsync", media.video("noi.mp4", 540, 960, 30.0))
    ctx = _run(media, tmp_path)
    assert ctx.stations["lipsync"].fallback is None and calls[0]["src2"] is not None
    tl = _check(ctx)
    t = 0.0
    for c in tl["clips"]:
        if "avatar_v1" in c["src"]:
            assert c["in"] == pytest.approx(t, abs=0.002)  # khẩu hình đúng mốc giọng đọc
        t += c["out"] - c["in"]
