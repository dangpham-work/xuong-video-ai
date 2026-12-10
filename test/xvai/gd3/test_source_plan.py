"""T3.1: khung bám mặt, phụ đề từ lời chép, nhịp zoom."""

import pytest

from app.xvai import source_plan as sp
from app.xvai.pipeline.context import JobContext
from app.xvai.stations import reframe


def test_crop_for_face_centers_and_clamps():
    # 1920x1080 phóng lên cao 1920 → rộng 3413; khung 1080.
    assert sp.crop_for_face(0.5, 1920, 1080) == 0.5
    assert sp.crop_for_face(0.0, 1920, 1080) == 0.0
    assert sp.crop_for_face(1.0, 1920, 1080) == 1.0
    assert 0.7 < sp.crop_for_face(0.65, 1920, 1080) < 0.75
    assert sp.crop_for_face(0.2, 1080, 1920) == 0.5  # nguồn đã dọc: không cắt


def test_beat_clips_cover_range_and_alternate_zoom():
    clips = sp.beat_clips("a.mp4", 2.0, 12.5, 0.3, beat=3.5, punch=0.08)
    assert clips[0]["in"] == 2.0 and clips[-1]["out"] == 12.5
    assert all(a["out"] == b["in"] for a, b in zip(clips, clips[1:]))
    assert [c["zoom"] for c in clips] == [0.0, 0.08, 0.0]
    assert all(c["out"] - c["in"] >= 1.0 for c in clips)


def _ctx(tmp_path, words):
    c = JobContext.create(tmp_path, {})
    c.data["transcribe"] = {"segments": [{"src": "a.mp4", "start": words[0][1], "end": words[-1][2],
                                          "text": " ".join(w[0] for w in words),
                                          "words": [{"w": w, "start": s, "end": e} for w, s, e in words]}]}
    return c


def test_captions_map_cut_ranges_to_output_time(tmp_path):
    words = [("Xin", 0.0, 0.3), ("chào", 0.3, 0.6), ("bỏ", 1.0, 1.4), ("giá", 3.0, 3.3), ("rẻ", 3.3, 3.6)]
    c = _ctx(tmp_path, words)
    lines = sp.captions_for_ranges(c, "a.mp4", [(0.0, 0.8), (2.8, 4.0)])
    text = " ".join(ln["text"] for ln in lines)
    assert "bỏ" not in text and "giá rẻ" in text
    gia = next(w for ln in lines for w in ln["words"] if w["w"] == "giá")
    assert gia["start"] == pytest.approx(0.8 + (3.0 - 2.8), abs=1e-3)


def test_crop_at_uses_samples_inside_segment(tmp_path):
    c = JobContext.create(tmp_path, {})
    c.data["reframe"] = {"samples": {"a.mp4": [[0, 0.2], [1, 0.22], [10, 0.9]]}}
    assert sp.crop_at(c, "a.mp4", 0, 2) == pytest.approx(0.21)
    assert sp.crop_at(c, "a.mp4", 9.5, 11) == 0.9
    assert sp.crop_at(c, "b.mp4", 0, 2) == 0.5


def test_reframe_station_updates_scene_crop(tmp_path, monkeypatch):
    c = JobContext.create(tmp_path, {})
    (c.temp_dir("ingest") / "v.mp4").write_bytes(b"x")
    rel = "workspace_temp/ingest/v.mp4"
    c.data["ingest"] = {"media": [{"path": rel, "kind": "video", "width": 1920, "height": 1080, "duration": 8}]}
    c.data["scenes"] = {"shots": [{"src": rel, "in": 0, "out": 4, "kind": "video", "crop_x": 0.5}]}
    monkeypatch.setattr(reframe, "detect_faces", lambda *a: [(0.0, 0.8), (1.0, 0.8)])
    res = reframe.run_reframe(c, {})
    assert res.fallback is None
    assert c.data["scenes"]["shots"][0]["crop_x"] == sp.crop_for_face(0.8, 1920, 1080)


def test_reframe_without_face_keeps_center(tmp_path, monkeypatch):
    c = JobContext.create(tmp_path, {})
    c.data["ingest"] = {"media": []}
    monkeypatch.setattr(reframe, "detect_faces", lambda *a: [])
    assert reframe.run_reframe(c, {}).fallback == "giua_khung"
