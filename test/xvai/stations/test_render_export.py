import json
import shutil

import pytest

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.pipeline.station import StationError
from app.xvai.pipeline.timeline import dump_timeline, load_timeline
from app.xvai.render.runner import RenderError, RenderResult
from app.xvai.stations import render as render_station
from app.xvai.stations.export import run_export
from app.xvai.stations.render import run_render


def _ctx_with_timelines(tmp_path, n=2, src_name="a.mp4"):
    c = JobContext.create(tmp_path / "jobs", inputs={}, recipe_id="ban_hang_tu_clip")
    (c.job_dir / "output").mkdir(exist_ok=True)
    paths = []
    for k in range(1, n + 1):
        t = load_timeline({"version": 1, "canvas": {"width": 360, "height": 640},
                           "clips": [{"src": f"workspace_temp/ingest/{src_name}", "in": 0, "out": 2.0}],
                           "texts": [{"text": f"Hook {k}", "start": 0, "end": 1.5, "style": "hook"}],
                           "metadata": {"template": "hook_can_canh", "variant": k, "hook": f"Hook {k}",
                                        "music": f"bai_{k}.mp3"}})
        p = c.job_dir / "output" / f"timeline_v{k}.json"
        dump_timeline(t, p)
        paths.append(c.relpath(p))
    c.data["plan_sales"] = {"timelines": paths, "template": "hook_can_canh"}
    c.data["script"] = {"hooks": [f"Hook {k}" for k in range(1, n + 1)], "body": ["a", "b", "c"], "cta": "Mua",
                        "caption": "Áo đẹp mát", "hashtags": ["#ao", "#dep", "#sale"], "source": "mau"}
    return c


@pytest.mark.ffmpeg
def test_render_station_outputs_each_variant(media, tmp_path):
    c = _ctx_with_timelines(tmp_path)
    shutil.copyfile(media.video("a.mp4", 360, 640, 3.0), c.temp_dir("ingest") / "a.mp4")
    run_render(c, {})
    videos = c.data["render"]["videos"]
    assert [v["variant"] for v in videos] == [1, 2] and [v["path"] for v in videos] == ["output/v1.mp4", "output/v2.mp4"]
    assert all(c.resolve(v["path"]).is_file() and v["encoder"] == "libx264" and v["seconds"] > 0 for v in videos)


def test_render_continues_after_one_failure(tmp_path, monkeypatch):
    c = _ctx_with_timelines(tmp_path, n=3)
    calls = []

    def fake(t, base, out, encoder=None, timeout=900):
        calls.append(out.name)
        if out.name == "v2.mp4":
            raise RenderError("ffmpeg lỗi giả")
        out.write_bytes(b"x")
        return RenderResult(video=out, ass=None, timeline=out, encoder="libx264", seconds=1.0)

    monkeypatch.setattr(render_station, "render_timeline", fake)
    result = run_render(c, {})
    assert calls == ["v1.mp4", "v2.mp4", "v3.mp4"]
    assert [v["variant"] for v in c.data["render"]["videos"]] == [1, 3]
    assert any("phiên bản 2" in n for n in result.notes)


def test_render_all_fail_raises(tmp_path, monkeypatch):
    c = _ctx_with_timelines(tmp_path, n=2)
    monkeypatch.setattr(render_station, "render_timeline",
                        lambda *a, **k: (_ for _ in ()).throw(RenderError("hỏng")))
    with pytest.raises(StationError):
        run_render(c, {})


def _rendered(c, media):
    shutil.copyfile(media.video("a.mp4", 360, 640, 3.0), c.temp_dir("ingest") / "a.mp4")
    run_render(c, {})


@pytest.mark.ffmpeg
def test_export_writes_all_files(media, tmp_path):
    c = _ctx_with_timelines(tmp_path)
    _rendered(c, media)
    run_export(c, {"ai_label": True})
    out = c.job_dir / "output"
    for name in ("v1.jpg", "v2.jpg", "caption.txt", "metadata.json", "bao_cao.md"):
        assert (out / name).is_file(), name
    assert (out / "v1.jpg").read_bytes()[:3] == b"\xff\xd8\xff"
    assert (out / "caption.txt").read_text("utf-8").strip() == "Áo đẹp mát\n\n#ao #dep #sale"
    meta = json.loads((out / "metadata.json").read_text("utf-8"))
    assert meta["recipe"] == "ban_hang_tu_clip" and meta["template"] == "hook_can_canh"
    assert meta["ai_disclosure"] == "Generated with Xuong Video AI" and meta["ai_label"] is True
    v1 = meta["variants"][0]
    assert v1["hook"] == "Hook 1" and v1["music"] == "bai_1.mp3" and v1["encoder"] == "libx264"
    assert v1["video"] == "v1.mp4" and v1["duration"] == pytest.approx(2.0, abs=0.1)
    assert str(c.job_dir) not in (out / "metadata.json").read_text("utf-8")


def test_export_without_ai_label_has_no_disclosure(tmp_path):
    c = _ctx_with_timelines(tmp_path, n=1)
    c.data["render"] = {"videos": []}
    run_export(c, {"ai_label": False})
    meta = json.loads((c.job_dir / "output" / "metadata.json").read_text("utf-8"))
    assert "ai_disclosure" not in meta and meta["ai_label"] is False


def test_report_lists_fallbacks_in_vietnamese(tmp_path):
    c = _ctx_with_timelines(tmp_path, n=1)
    c.data["render"] = {"videos": []}
    c.stations["script"] = StationState(status="done", started_at="2026-12-06T10:00:00+07:00",
                                        ended_at="2026-12-06T10:00:02+07:00", fallback="mau", notes=["ghi chú A"])
    c.stations["silence_cut"] = StationState(status="skipped")
    c.stations["scenes"] = StationState(status="done", fallback="la_qua")
    run_export(c, {})
    report = (c.job_dir / "output" / "bao_cao.md").read_text("utf-8")
    assert "mẫu kịch bản" in report and "ghi chú A" in report and "2,0 giây" in report
    assert "bỏ qua" in report and "la_qua" in report
