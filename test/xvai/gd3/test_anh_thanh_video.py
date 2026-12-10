"""T3.4 (M11): phông studio, cảnh chuyển động AI và công thức anh_thanh_video."""

import json

import pytest
from PIL import Image, ImageDraw

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.runner import start_job
from app.xvai.pipeline.station import StationError
from app.xvai.stations import motion, studio

from .conftest import stream_info


def _image_ctx(tmp_path, transparent=False):
    c = JobContext.create(tmp_path / "jobs", {})
    p = c.temp_dir("ingest") / "a.png"
    if transparent:
        im = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((100, 100, 300, 300), fill=(200, 30, 30, 255))
    else:
        im = Image.new("RGB", (400, 300), (200, 30, 30))
    im.save(p)
    c.data["ingest"] = {"media": [{"path": c.relpath(p), "kind": "image", "duration": 0.0, "width": 400,
                                   "height": 300, "has_audio": False, "original_name": "a.png"}]}
    return c


def test_studio_without_service_keeps_photo_on_backdrop(tmp_path, no_services):
    c = _image_ctx(tmp_path)
    res = studio.run_studio(c, {"backdrop": "am"})
    assert res.fallback == "giu_nen_goc"
    with Image.open(c.resolve(c.data["studio"]["media"][0]["path"])) as im:
        assert im.size == (1080, 1920)
        assert im.getpixel((540, round(1920 * 0.45))) == (200, 30, 30)  # sản phẩm ở giữa
        assert im.getpixel((5, 5))[0] > 240  # góc là phông sáng


def test_transparent_png_used_directly(tmp_path, no_services):
    c = _image_ctx(tmp_path, transparent=True)
    assert studio.run_studio(c, {}).fallback is None


def test_studio_uses_cutout_service_and_records_cost(tmp_path, fake_service):
    cut = tmp_path / "cut.png"
    im = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((150, 50, 250, 250), fill=(10, 200, 10, 255))
    im.save(cut)
    calls = fake_service("cutout", cut)
    c = _image_ctx(tmp_path)
    assert studio.run_studio(c, {}).fallback is None
    assert len(calls) == 1 and c.data["cost"]["gpu_seconds"] == 36.0


def test_studio_rejects_unknown_backdrop_and_missing_image(tmp_path, no_services):
    with pytest.raises(StationError):
        studio.run_studio(_image_ctx(tmp_path), {"backdrop": "../x"})
    c = JobContext.create(tmp_path / "j2", {})
    c.data["ingest"] = {"media": []}
    with pytest.raises(StationError, match="ảnh"):
        studio.run_studio(c, {})


def test_motion_without_service_falls_back(tmp_path, no_services):
    c = _image_ctx(tmp_path)
    assert motion.run_motion(c, {}).fallback == "ken_burns"
    assert c.data["motion"]["media"][0]["kind"] == "image" and "ai_flags" not in c.data


@pytest.mark.ffmpeg
def test_motion_service_makes_video_and_forces_ai_label(tmp_path, media, fake_service):
    fake_service("motion", media.video("ai.mp4", 540, 960, 2.0, audio=False))
    c = _image_ctx(tmp_path)
    assert motion.run_motion(c, {}).fallback is None
    item = c.data["motion"]["media"][0]
    assert item["kind"] == "video" and item["duration"] == pytest.approx(2.0, abs=0.1)
    assert c.data["ai_flags"]["reasons"]


@pytest.mark.ffmpeg
def test_recipe_end_to_end(tmp_path, media, fake_voice, no_services):
    images = [str(media.image("a.png")), str(media.image("b.png", 800, 400))]
    ctx = start_job("anh_thanh_video", {"images": images, "product_name": "Son dưỡng", "price": "99k",
                                        "highlights": "mềm môi\nlâu trôi", "variants": 1, "duration": 10,
                                        "ai_motion": True}, tmp_path / "jobs")
    info = stream_info(ctx.resolve(ctx.data["render"]["videos"][0]["path"]))
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    meta = json.loads((ctx.job_dir / "output" / "metadata.json").read_text("utf-8"))
    assert meta["recipe"] == "anh_thanh_video" and meta["ai_label"] is False
