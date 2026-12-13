"""T4.3: hồ sơ shop vào video. Trạm lập kế hoạch ghi `brand` vào Timeline, bộ dựng chỉ đọc."""

import subprocess

import pytest

from app.xvai.pipeline.timeline import TimelineError, load_timeline
from app.xvai.render import ass
from app.xvai.render.command import MediaInfo, build_render_plan
from app.xvai.stations import shop_brand
from app.xvai.stations.plan_sales import run_plan_sales

from .plan_fixtures import make_ctx


def _plan(c, songs):
    run_plan_sales(c, {"template": "hook_can_canh", "price": "199k", "music_dir": str(songs)})
    return [load_timeline(c.resolve(p)) for p in c.data["plan_sales"]["timelines"]]


def _with_logo(c, name="uploads/shop_logo.png"):
    path = c.job_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"png")
    return name


# ---------- chọn màu chữ đọc được ----------

def test_text_on_dark_color_is_white_and_on_light_color_is_dark():
    assert shop_brand.text_color_for("#1A237E") == "#FFFFFF"
    assert shop_brand.text_color_for("#FFF59D") == shop_brand.settings()["dark_text"]
    for color in ("#000000", "#FFFFFF", "#FF5722", "#00BCD4", "#FFEB3B", "#7B1FA2"):
        text = shop_brand.text_color_for(color)
        assert shop_brand.contrast(color, text) >= shop_brand.settings()["min_contrast"], color


@pytest.mark.parametrize("bad", ["red", "#FFF", "#GGGGGG", "FF0000", "#FF00001", ""])
def test_bad_hex_colour_rejected(bad):
    with pytest.raises(ValueError):
        shop_brand.normalize_color(bad)


def test_hex_colour_normalized_upper():
    assert shop_brand.normalize_color(" #ff5722 ") == "#FF5722"


# ---------- Timeline ----------

def test_timeline_brand_optional_and_validated():
    base = {"version": 1, "clips": [{"src": "a.mp4", "in": 0, "out": 2}]}
    assert load_timeline(base).brand is None
    t = load_timeline(base | {"brand": {"logo": "uploads/shop_logo.png", "logo_box": {"x": 0.8, "y": 0.03,
                                                                                     "width": 0.14, "height": 0.06},
                                        "accent": "#FF5722", "accent_text": "#111111"}})
    assert t.brand.logo == "uploads/shop_logo.png" and t.brand.accent == "#FF5722"
    with pytest.raises(TimelineError):
        load_timeline(base | {"brand": {"logo": "../ngoai.png"}})
    with pytest.raises(TimelineError):
        load_timeline(base | {"brand": {"accent": "đỏ", "accent_text": "#FFFFFF"}})
    with pytest.raises(TimelineError):  # có màu nền thì phải có màu chữ
        load_timeline(base | {"brand": {"accent": "#FF5722"}})


# ---------- trạm lập kế hoạch ----------

def test_no_shop_profile_gives_no_brand(tmp_path):
    c, songs = make_ctx(tmp_path)
    assert all(t.brand is None for t in _plan(c, songs))


def test_shop_profile_goes_into_every_timeline(tmp_path):
    c, songs = make_ctx(tmp_path)
    c.data["shop"] = {"logo": _with_logo(c), "accent_color": "#FFF59D"}
    for t in _plan(c, songs):
        assert t.brand.logo == "uploads/shop_logo.png"
        assert t.brand.accent == "#FFF59D"
        assert t.brand.accent_text == shop_brand.settings()["dark_text"]  # nền nhạt thì chữ tối
        box = t.brand.logo_box
        assert 0 < box.x and box.x + box.width <= 1 and box.y + box.height <= 1


def test_missing_logo_file_is_skipped_with_note(tmp_path):
    c, songs = make_ctx(tmp_path)
    c.data["shop"] = {"logo": "uploads/khong_co.png", "accent_color": "#1A237E"}
    result = run_plan_sales(c, {"template": "hook_can_canh", "music_dir": str(songs)})
    t = load_timeline(c.resolve(c.data["plan_sales"]["timelines"][0]))
    assert t.brand.logo is None and t.brand.accent == "#1A237E"
    assert any("logo" in n for n in result.notes)


# ---------- phụ đề ASS ----------

def _tl(**brand):
    return load_timeline({"version": 1, "clips": [{"src": "a.mp4", "in": 0, "out": 2}],
                          "texts": [{"text": "Bấm giỏ hàng", "start": 0, "end": 2, "style": "cta"},
                                    {"text": "199k", "start": 0, "end": 1, "style": "price"}],
                          **({"brand": brand} if brand else {})})


def _style(text: str, name: str) -> list[str]:
    line = next(x for x in text.splitlines() if x.startswith(f"Style: {name},"))
    return line.split(",")


def test_ass_uses_shop_colour_for_cta_and_price_box():
    plain = ass.build_ass(_tl())
    branded = ass.build_ass(_tl(accent="#FF5722", accent_text="#111111"))
    for name in ("cta", "price"):
        st = _style(branded, name)
        assert st[3] == "&H00111111"  # chữ
        assert st[5] == "&H002257FF"  # hộp nền: &HAABBGGRR
    assert _style(branded, "hook") == _style(plain, "hook")
    assert ass.build_ass(_tl()) == plain  # không đổi bảng kiểu dùng chung


# ---------- lệnh FFmpeg ----------

def _plan_cmd(t, tmp_path):
    media = {"a.mp4": MediaInfo(duration=5, width=1080, height=1920, has_audio=False)}
    return build_render_plan(t, tmp_path, media, None, tmp_path / "o.mp4", "libx264", tmp_path / "w")


def test_render_plan_overlays_logo_only_when_present(tmp_path):
    without = _plan_cmd(_tl(), tmp_path).final_cmd
    assert "overlay" not in without[without.index("-filter_complex") + 1]
    assert without.count("-i") == 2
    t = _tl(logo="uploads/shop_logo.png", logo_box={"x": 0.8, "y": 0.03, "width": 0.14, "height": 0.06})
    cmd = _plan_cmd(t, tmp_path).final_cmd
    assert str(tmp_path / "uploads/shop_logo.png") in cmd
    graph = cmd[cmd.index("-filter_complex") + 1]
    # 1080×1920: hộp logo 151,2×115,2 làm tròn lên số chẵn, góc trên trái ở (864, 58)
    assert "scale=152:116:force_original_aspect_ratio=decrease" in graph
    assert "overlay=x=864:y=58" in graph


# ---------- kịch bản dùng câu kêu gọi của shop ----------

def test_script_uses_shop_cta(tmp_path, monkeypatch):
    from app.xvai.pipeline.context import JobContext
    from app.xvai.stations import script
    from app.xvai.stations.script import run_script

    monkeypatch.setattr(script, "llm_configured", lambda: False)

    c = JobContext.create(tmp_path / "jobs", inputs={})
    c.data["shop"] = {"cta": "Ghé shop Mộc An, freeship đơn từ 99k!"}
    run_script(c, {"product": "Áo thun", "highlights": ["Mát"], "variants": 2, "duration": 20})
    assert c.data["script"]["cta"] == "Ghé shop Mộc An, freeship đơn từ 99k!"


# ---------- dựng thật ----------

@pytest.mark.ffmpeg
def test_real_render_shows_logo_top_right(media, tmp_path):
    from app.xvai.render.runner import render_timeline

    media.video("a.mp4", 640, 360, 3.0, audio=False, source="color")
    logo = tmp_path / "uploads" / "shop_logo.png"
    logo.parent.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:size=200x200",
                    "-frames:v", "1", str(logo)], check=True)
    t = load_timeline({"version": 1, "canvas": {"width": 360, "height": 640, "fps": 30},
                       "clips": [{"src": "a.mp4", "in": 0, "out": 2}],
                       "brand": {"logo": "uploads/shop_logo.png",
                                 "logo_box": {"x": 0.8, "y": 0.03, "width": 0.14, "height": 0.06}}})
    out = render_timeline(t, tmp_path, tmp_path / "out" / "v.mp4", encoder="libx264").video
    frame = tmp_path / "f.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", str(out), "-frames:v", "1", str(frame)],
                   check=True)
    from PIL import Image

    img = Image.open(frame).convert("RGB")
    r, g, b = img.getpixel((round(360 * 0.87), round(640 * 0.06)))
    assert r > 180 and g < 80 and b < 80  # trong hộp logo: đỏ
    r, g, b = img.getpixel((20, 320))
    assert r < 40  # ngoài hộp: nền đen

