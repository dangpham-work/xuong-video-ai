import subprocess

import pytest

from app.xvai.pipeline.recipe import RecipeInputError, load_recipe, validate_inputs
from app.xvai.pipeline.station import load_builtin_stations, registered_stations


def test_recipe_loads_and_inputs_validate():
    r = load_recipe("ban_hang_tu_clip")
    load_builtin_stations()
    assert [s.use for s in r.steps] == ["ingest", "silence_cut", "scenes", "transcribe", "script", "compliance",
                                        "review", "tts", "caption", "plan_sales", "render", "export"]
    assert all(s.use in registered_stations() for s in r.steps)
    tpl = next(i for i in r.inputs if i.key == "template_style")
    assert len(tpl.options) == 5
    ok = validate_inputs(r, {"clips": ["/a.mp4"], "product_name": "Áo", "highlights": "mát"})
    assert ok["variants"] == 3 and ok["cut_silence"] is True and ok["transcribe"] is False
    assert ok["voice"] == "vieneu:Trúc Ly"
    assert ok["compliance_mode"] == "thay_the"
    with pytest.raises(RecipeInputError) as err:
        validate_inputs(r, {"clips": [], "highlights": "x", "variants": 9})
    msgs = " ".join(err.value.errors.values()) if isinstance(err.value.errors, dict) else str(err.value.errors)
    assert "Tên sản phẩm" in msgs


@pytest.mark.ffmpeg
def test_recipe_runs_end_to_end_minimal(media, tmp_path, monkeypatch):
    from app.services import voice as voice_service
    from app.xvai.pipeline.runner import start_job
    from app.xvai.stations import script as script_station

    def fake_tts(text, voice_name, voice_rate, voice_file, **kw):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"sine=frequency=260:sample_rate=24000:duration={max(0.4, len(text) / 15):.3f}",
                        voice_file], check=True)
        return object()

    monkeypatch.setattr(script_station, "llm_configured", lambda: False)
    monkeypatch.setattr(voice_service, "tts", fake_tts)
    monkeypatch.setattr(voice_service, "parse_voice_name", lambda v: v)
    clips = [str(media.video(f"c{n}.mp4", 640, 360, 6.0, source=s))
             for n, s in enumerate(["testsrc2", "smptehdbars", "mandelbrot"])]
    ctx = start_job("ban_hang_tu_clip", {
        "clips": clips, "product_name": "Áo thun cotton", "price": "199k",
        "highlights": "thấm hút mồ hôi\nform rộng", "variants": 3, "duration": 15, "cut_silence": False,
    }, root=tmp_path / "jobs")
    assert {k: v.status for k, v in ctx.stations.items()} == {
        "ingest": "done", "silence_cut": "skipped", "scenes": "done", "transcribe": "skipped", "script": "done",
        "compliance": "done", "review": "skipped",
        "tts": "done", "caption": "done", "plan_sales": "done", "render": "done", "export": "done"}
    out = ctx.job_dir / "output"
    for k in (1, 2, 3):
        info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                               "-of", "csv=p=0", str(out / f"v{k}.mp4")], capture_output=True, text=True,
                              check=True).stdout
        assert "video,1080,1920" in info and "audio" in info
        assert (out / f"subtitles_v{k}.ass").is_file() and (out / f"v{k}.jpg").is_file()
    assert "mẫu kịch bản" in (out / "bao_cao.md").read_text("utf-8")
