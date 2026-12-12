"""T3.3 (M9): chọn đoạn hay và công thức cat_livestream."""

import json

import pytest

from app.xvai.pipeline import station as station_mod
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.runner import start_job
from app.xvai.pipeline.station import StationError, StationResult
from app.xvai.render.probe import probe_streams
from app.xvai.source_plan import captions_for_ranges
from app.xvai.stations import highlights as hl
from app.xvai.stations.plan_clips import clip_ranges


def _segments(src, n, every=5.0, sale_at=()):
    out = []
    for i in range(n):
        text = "Chốt đơn áo này giảm còn 199k freeship" if i in sale_at else "Mình nói chuyện linh tinh thôi"
        words = text.split()
        a = i * every
        w = [{"w": x, "start": round(a + j * 0.4, 2), "end": round(a + j * 0.4 + 0.3, 2)} for j, x in enumerate(words)]
        out.append({"src": src, "start": a, "end": a + every - 0.5, "text": text, "words": w})
    return out


def _ctx(tmp_path, duration=200.0, segments=None):
    c = JobContext.create(tmp_path, {})
    c.data["ingest"] = {"media": [{"path": "v.mp4", "kind": "video", "duration": duration, "width": 1920,
                                   "height": 1080, "has_audio": False, "original_name": "live.mp4"}]}
    if segments is not None:
        c.data["transcribe"] = {"segments": segments}
    return c


def test_keyword_score_counts_price_and_phrases():
    assert hl.keyword_score("linh tinh") == 0
    assert hl.keyword_score("Chốt đơn giảm còn 199k") > hl.keyword_score("giảm")
    assert hl.keyword_score("giám đốc") == 0  # «giá» không khớp giữa từ khác


def test_picks_sale_segments_without_overlap(tmp_path, monkeypatch):
    monkeypatch.setattr("app.xvai.stations.script.llm_configured", lambda: False)
    c = _ctx(tmp_path, segments=_segments("v.mp4", 40, sale_at={10, 11, 30}))
    hl.run_highlights(c, {"count": 3})
    got = c.data["highlights"]["segments"]
    assert len(got) == 3
    for a, b in zip(got, got[1:]):
        assert a["end"] <= b["start"]
    assert all(15 <= s["end"] - s["start"] <= 60 for s in got)
    assert any(s["start"] <= 50.5 < s["end"] for s in got) and any(s["start"] <= 150.5 < s["end"] for s in got)
    assert all(0 < len(s["headline"]) <= 43 for s in got)


def test_without_transcript_falls_back_to_windows(tmp_path):
    c = _ctx(tmp_path, duration=130)
    res = hl.run_highlights(c, {"count": 4})
    assert res.fallback == "khong_chep_loi"
    segs = c.data["highlights"]["segments"]
    assert len(segs) >= 3 and all(a["end"] <= b["start"] for a, b in zip(segs, segs[1:]))


def test_too_short_video_is_input_error(tmp_path):
    with pytest.raises(StationError, match="quá ngắn"):
        hl.run_highlights(_ctx(tmp_path, duration=8), {"count": 3})


def test_llm_headlines_used_and_cost_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr("app.xvai.stations.script.llm_configured", lambda: True)
    monkeypatch.setattr("app.xvai.stations.script._call_llm",
                        lambda p: json.dumps({"headlines": ["Áo này đáng mua", "Giảm sốc hôm nay"]}))
    c = _ctx(tmp_path, segments=_segments("v.mp4", 30, sale_at={5, 20}))
    hl.run_highlights(c, {"count": 2})
    assert [s["headline"] for s in c.data["highlights"]["segments"]] == ["Áo này đáng mua", "Giảm sốc hôm nay"]
    assert c.data["cost"]["items"][0]["kind"] == "llm"


def test_clip_ranges_intersect_speech():
    assert clip_ranges([(0, 5), (6, 12), (20, 30)], 4, 22) == [(4, 5), (6, 12), (20, 22)]
    assert clip_ranges([(0, 1)], 5, 9) == [(5, 9)]


def test_caption_word_on_cut_edge_is_kept_and_clamped(tmp_path):
    c = JobContext.create(tmp_path, {})
    c.data["transcribe"] = {"segments": [{"src": "v.mp4", "words": [{"w": "giá", "start": 0.9, "end": 1.5}]}]}
    lines = captions_for_ranges(c, "v.mp4", [(1.0, 2.0)])
    assert lines[0]["words"][0]["start"] == 0.0 and lines[0]["words"][0]["end"] == 0.5


@pytest.mark.ffmpeg
def test_recipe_renders_clips(tmp_path, media, monkeypatch):
    station_mod.load_builtin_stations()
    monkeypatch.setattr("app.xvai.stations.script.llm_configured", lambda: False)

    def fake(ctx, params):
        ctx.data["transcribe"] = {"segments": _segments(ctx.data["ingest"]["media"][0]["path"], 10, sale_at={2, 7})}
        return StationResult()

    monkeypatch.setitem(station_mod._REGISTRY, "transcribe", fake)
    clip = media.video("live.mp4", w=640, h=360, seconds=50.0)
    ctx = start_job("cat_livestream", {"video": [str(clip)], "variants": 2}, tmp_path / "jobs")
    videos = ctx.data["render"]["videos"]
    assert len(videos) == 2
    for v in videos:
        info = probe_streams(ctx.resolve(v["path"]), timeout=60)
        assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
        assert 14 <= info["duration"] <= 61
    assert "điểm" in (ctx.job_dir / "output" / "bao_cao.md").read_text("utf-8")


def test_headline_does_not_split_inside_price():
    text = "Giá chỉ 199.000, mua 2 giảm 50%. Rẻ hơn mình nghĩ nhiều"
    assert hl._headline_fallback(text, 42) == "Giá chỉ 199.000, mua 2 giảm 50%"


def test_long_whisper_segment_is_split_into_sentences():
    words = []
    for i in range(60):  # một đoạn 30 giây, dấu chấm sau mỗi 10 từ; "199.000" không phải cuối câu
        w = "199.000" if i % 10 == 3 else f"từ{i}" + ("." if i % 10 == 9 else "")
        words.append({"w": w, "start": i * 0.5, "end": i * 0.5 + 0.4})
    out = hl.split_sentences([{"src": "v.mp4", "start": 0, "end": 30, "text": "x", "words": words}])
    assert len(out) == 6
    assert out[1]["start"] == 5.0 and out[0]["text"].endswith("từ9.")
    no_words = [{"src": "v.mp4", "start": 0, "end": 5, "text": "a", "words": []}]
    assert hl.split_sentences(no_words) == no_words


def test_headline_picks_clause_with_offer_when_sentence_is_long():
    text = "Giặn máy thoải mái, không bị nhăn nhiều, giá chỉ 199.000, mua 2 giảm 50%, rẻ hơn mình nghĩ nhiều lắm"
    head = hl._headline_fallback(text, 42)
    assert "199.000" in head and "giảm 50%" in head and len(head) <= 42 and "…" not in head


def test_headline_prefers_offer_over_short_greeting():
    from app.xvai.stations.highlights import _headline_fallback

    text = ("Combo hai giày thể thao giảm ngay 50% nhập mã giảm giá liền nha. "
            "Chào cả nhà, em giới thiệu nồi chiên không dầu loại mới nhất năm nay nha.")
    head = _headline_fallback(text, 42)
    assert head.startswith("Combo hai giày thể thao") and len(head) <= 42
