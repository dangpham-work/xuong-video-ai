import pytest

from app.xvai.pipeline.timeline import load_timeline
from app.xvai.stations.plan_sales import run_plan_sales

from .plan_fixtures import make_ctx


def plan(c, songs, template, **params):
    result = run_plan_sales(c, {"template": template, "price": "199k", "music_dir": str(songs)} | params)
    return result, [load_timeline(c.resolve(p)) for p in c.data["plan_sales"]["timelines"]]


def test_split_compare_layout(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, "so_sanh_truoc_sau")
    split = t.clips[1]
    media = c.data["ingest"]["media"]
    assert split.layout == "split" and split.src == media[0]["path"] and split.src_b == media[1]["path"]
    titles = [x for x in t.texts if x.style == "title"]
    assert titles and titles[0].text == "TRƯỚC / SAU"
    assert titles[0].start == pytest.approx(t.clips[0].out - t.clips[0].in_ - 0.3, abs=0.31)


def test_split_compare_single_media_falls_back(tmp_path):
    c, songs = make_ctx(tmp_path, media=[("v0.mp4", "video", 12.0)], variants=1)
    result, [t] = plan(c, songs, "so_sanh_truoc_sau")
    assert all(cl.layout == "full" for cl in t.clips)
    assert result.fallback == "mau_hook_can_canh" and result.notes
    assert t.metadata["template"] == "hook_can_canh"


def test_numbered_titles_follow_body_timing(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, "top_3_ly_do")
    tl = {x["id"]: x for x in c.data["tts"]["variants"][0]["timeline"]}
    titles = [x for x in t.texts if x.style == "title"]
    assert [x.text for x in titles] == ["1", "2", "3"]
    for n, x in enumerate(titles, 1):
        assert x.start == pytest.approx(tl[f"body_{n}"]["start"]) and x.end == pytest.approx(tl[f"body_{n}"]["end"])


def test_countdown_before_cta(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, "flash_sale")
    tl = c.data["tts"]["variants"][0]["timeline"]
    cta_start = tl[-1]["start"]
    titles = [x for x in t.texts if x.style == "title"]
    assert [x.text for x in titles] == ["3", "2", "1"]
    assert titles[-1].end == pytest.approx(cta_start) and titles[0].start == pytest.approx(cta_start - 3)
    price = next(x for x in t.texts if x.style == "price")
    assert price.start == pytest.approx(tl[0]["end"]) and price.end == pytest.approx(20.5)


@pytest.mark.ffmpeg
@pytest.mark.parametrize("template", ["hook_can_canh", "review_chan_that", "so_sanh_truoc_sau",
                                      "top_3_ly_do", "flash_sale"])
def test_all_five_templates_render(media, tmp_path, template):
    import shutil
    import subprocess

    from app.xvai.pipeline.context import JobContext
    from app.xvai.render.runner import render_timeline

    c = JobContext.create(tmp_path / "jobs", inputs={})
    items = []
    for n, source in enumerate(["testsrc2", "smptehdbars"]):
        src = media.video(f"s{n}.mp4", 360, 640, 6.0, source=source)
        dst = c.temp_dir("ingest") / src.name
        shutil.copyfile(src, dst)
        items.append({"path": c.relpath(dst), "kind": "video", "duration": 6.0, "width": 360, "height": 640,
                      "fps": 25.0, "has_audio": True, "source": "file", "original_name": src.name})
    c.data["ingest"] = {"media": items, "rejected": []}
    voice = media.tone("voice.wav", 8.0)
    shutil.copyfile(voice, c.temp_dir("tts") / "voice_v1.wav")
    ids = ["hook_1", "body_1", "body_2", "body_3", "cta"]
    timeline = [{"id": sid, "start": i * 1.6, "end": i * 1.6 + 1.5} for i, sid in enumerate(ids)]
    timeline[-1]["end"] = 8.0
    c.data["script"] = {"hooks": ["Hook thử"], "body": ["a", "b", "c"], "cta": "Mua ngay",
                        "caption": "x", "hashtags": ["#a", "#b", "#c"], "source": "mau"}
    c.data["tts"] = {"sentences": [], "variants": [{"variant": 1, "voice": "workspace_temp/tts/voice_v1.wav",
                                                    "duration": 8.0, "timeline": timeline}]}
    c.data["caption"] = {"variants": [{"variant": 1, "lines": [
        {"text": "Giá chỉ 199k", "start": 1.6, "end": 3.1,
         "words": [{"w": "Giá", "start": 1.6, "end": 2.0}, {"w": "chỉ", "start": 2.0, "end": 2.4},
                   {"w": "199k", "start": 2.4, "end": 3.1}]}]}]}
    songs = tmp_path / "songs"
    songs.mkdir()
    shutil.copyfile(media.tone("nhac.wav", 3.0, freq=500), songs / "nhac.wav")
    run_plan_sales(c, {"template": template, "price": "199k", "music_dir": str(songs), "ai_label": True,
                       "canvas": {"width": 360, "height": 640}})
    t = load_timeline(c.resolve("output/timeline_v1.json"))
    res = render_timeline(t, c.job_dir, c.job_dir / "output" / "v1.mp4", encoder="libx264", timeout=300)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                          "-of", "csv=p=0", str(res.video)], capture_output=True, text=True, check=True).stdout
    assert "video,360,640" in out and "audio" in out
