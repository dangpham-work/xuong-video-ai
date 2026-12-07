import json

import pytest

from app.xvai.pipeline.timeline import load_timeline, timeline_duration
from app.xvai.stations.plan_sales import run_plan_sales

from .plan_fixtures import make_ctx


def plan(c, songs, **params):
    result = run_plan_sales(c, {"template": "hook_can_canh", "price": "199k", "music_dir": str(songs)} | params)
    tls = [load_timeline(c.resolve(p)) for p in c.data["plan_sales"]["timelines"]]
    return result, tls


def test_one_timeline_per_variant_and_valid(tmp_path):
    c, songs = make_ctx(tmp_path)
    _, tls = plan(c, songs)
    assert c.data["plan_sales"]["timelines"] == [f"output/timeline_v{k}.json" for k in (1, 2, 3)]
    assert len(tls) == 3 and c.data["plan_sales"]["template"] == "hook_can_canh"
    for k, t in enumerate(tls, 1):
        assert t.audio.voice == f"workspace_temp/tts/voice_v{k}.wav"
        assert t.canvas.width == 1080 and t.metadata["variant"] == k


def test_variants_differ_in_hook_music_and_order(tmp_path):
    c, songs = make_ctx(tmp_path)
    _, tls = plan(c, songs)
    hooks = [next(x.text for x in t.texts if x.style == "hook") for t in tls]
    assert len(set(hooks)) == 3
    assert len({t.audio.music for t in tls}) >= 2
    orders = [tuple((cl.src, cl.in_) for cl in t.clips[1:]) for t in tls]
    assert len(set(orders)) == 3
    assert len({(t.clips[0].src, t.clips[0].in_) for t in tls}) == 3  # mỗi bản một cảnh hook


def test_hook_shot_has_highest_score_for_v1(tmp_path):
    c, songs = make_ctx(tmp_path)
    _, tls = plan(c, songs)
    best = max(c.data["scenes"]["shots"], key=lambda s: s["score"])
    assert (tls[0].clips[0].src, tls[0].clips[0].in_) == (best["src"], best["in"])


def test_replanning_is_identical(tmp_path):
    c, songs = make_ctx(tmp_path)
    plan(c, songs)
    first = [c.resolve(p).read_text("utf-8") for p in c.data["plan_sales"]["timelines"]]
    plan(c, songs)
    assert [c.resolve(p).read_text("utf-8") for p in c.data["plan_sales"]["timelines"]] == first


def test_duration_matches_voice_plus_tail(tmp_path):
    c, songs = make_ctx(tmp_path, voice_seconds=23.4)
    _, tls = plan(c, songs)
    for t in tls:
        assert timeline_duration(t) == pytest.approx(23.9, abs=0.01)


def test_plan_fills_duration_with_short_clips(tmp_path):
    c, songs = make_ctx(tmp_path, media=[("a.png", "image", 0.0), ("b.png", "image", 0.0)], variants=1)
    _, [t] = plan(c, songs)
    assert timeline_duration(t) == pytest.approx(20.5, abs=0.01)
    assert len(t.clips) >= 7


def test_without_scenes_each_media_is_a_shot(tmp_path):
    c, songs = make_ctx(tmp_path, scenes=False, variants=1)
    _, [t] = plan(c, songs)
    assert timeline_duration(t) == pytest.approx(20.5, abs=0.01)
    assert all(cl.out - cl.in_ <= 2.5 + 1e-6 or cl is t.clips[-1] for cl in t.clips)


def test_texts_hook_caption_cta(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs)
    tl = c.data["tts"]["variants"][0]["timeline"]
    hook = next(x for x in t.texts if x.style == "hook")
    assert hook.text == "Hook số 1" and hook.start == 0 and hook.end == pytest.approx(tl[0]["end"])
    caps = [x for x in t.texts if x.style == "caption"]
    assert [x.text for x in caps] == [f"dòng body_{i}" for i in range(1, 5)]  # không lặp hook và CTA
    assert all(x.words for x in caps)
    cta = next(x for x in t.texts if x.style == "cta")
    assert cta.start == pytest.approx(tl[-1]["start"]) and cta.end == pytest.approx(20.5)


def test_ai_label_spans_video(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, ai_label=True)
    label = next(x for x in t.texts if x.style == "label")
    assert label.text == "Video có sử dụng AI" and label.start == 0 and label.end == pytest.approx(20.5)
    _, [t2] = plan(c, songs, ai_label=False)
    assert not [x for x in t2.texts if x.style == "label"]


def test_price_text_placed_by_template(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    tl = c.data["tts"]["variants"][0]["timeline"]
    _, [t] = plan(c, songs)  # after_hook, 2,5 s
    price = next(x for x in t.texts if x.style == "price")
    assert price.text == "199k" and price.start == pytest.approx(tl[0]["end"])
    assert price.end == pytest.approx(tl[0]["end"] + 2.5)
    _, [t] = plan(c, songs, template="review_chan_that")  # before_cta
    price = next(x for x in t.texts if x.style == "price")
    assert price.end == pytest.approx(tl[-1]["start"]) and price.start == pytest.approx(tl[-1]["start"] - 2.5)
    _, [t] = plan(c, songs, price="")
    assert not [x for x in t.texts if x.style == "price"]


def test_template_audio_and_fit(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, template="review_chan_that")
    assert t.audio.source_volume == pytest.approx(0.12) and t.audio.music_volume == pytest.approx(0.08)
    assert all(cl.fit == "blur" for cl in t.clips[1:])


def test_music_copied_into_job(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs)
    assert t.audio.music.startswith("workspace_temp/plan_sales/") and c.resolve(t.audio.music).is_file()


def test_no_music_dir_gives_note(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1, music=0)
    result, [t] = plan(c, songs)
    assert t.audio.music is None and any("nhạc" in n for n in result.notes)
    result, _ = plan(c, songs, music_dir=str(tmp_path / "khong_co"))
    assert any("nhạc" in n for n in result.notes)


def test_metadata_records_choices(tmp_path):
    c, songs = make_ctx(tmp_path, variants=1)
    plan(c, songs)
    data = json.loads(c.resolve("output/timeline_v1.json").read_text("utf-8"))
    assert data["metadata"]["template"] == "hook_can_canh" and data["metadata"]["hook"] == "Hook số 1"
    assert data["metadata"]["music"].startswith("bai_")


def test_missing_inputs_rejected(tmp_path):
    from app.xvai.pipeline.station import StationError
    c, songs = make_ctx(tmp_path, variants=1)
    del c.data["tts"]
    with pytest.raises(StationError):
        plan(c, songs)


@pytest.mark.parametrize("template", ["hook_can_canh", "flash_sale", "review_chan_that"])
def test_plan_valid_for_many_job_ids_and_lengths(tmp_path, template):
    # Lỗi đã gặp: cảnh áp chót bị cắt còn 0,4 s (< chuyển cảnh) với vài job_id.
    from app.xvai.pipeline.station import StationError
    for voice in (7.3, 13.9, 20.0, 26.45):
        c, songs = make_ctx(tmp_path / f"v{voice}", variants=2, voice_seconds=voice)
        for i in range(50):
            c.job_id = f"job-{i}"
            try:
                run_plan_sales(c, {"template": template, "music_dir": str(songs)})
            except StationError as err:
                pytest.fail(f"{template} voice={voice} job={i}: {err}")
            for p in c.data["plan_sales"]["timelines"]:
                t = load_timeline(c.resolve(p))
                assert timeline_duration(t) == pytest.approx(voice + 0.5, abs=0.01)
                assert all(cl.out - cl.in_ >= 1.0 - 1e-6 for cl in t.clips[1:])


def test_hook_never_longer_than_its_source(tmp_path):
    # Lỗi I1: clip đầu 0,6 s, score đều 0 → cảnh hook 1,0 s dài hơn nguồn.
    c, songs = make_ctx(tmp_path, media=[("ngan.mp4", "video", 0.6), ("v1.mp4", "video", 10.0)],
                        variants=2, voice_seconds=10.0, scenes=False)
    media = c.data["ingest"]["media"]
    run_plan_sales(c, {"template": "hook_can_canh", "music_dir": str(songs)})
    rooms = {m["path"]: (float("inf") if m["kind"] == "image" else m["duration"]) for m in media}
    for p in c.data["plan_sales"]["timelines"]:
        t = load_timeline(c.resolve(p))
        for cl in t.clips:
            assert cl.out <= rooms[cl.src] + 1e-6, (cl.src, cl.out)


def test_ai_label_sets_timeline_disclosure(tmp_path):
    """T2.7: bật nhãn AI thì Timeline mang chữ cho metadata MP4; tắt thì không."""
    from app.xvai.stations.export import load_labels

    c, songs = make_ctx(tmp_path, variants=1)
    _, [t] = plan(c, songs, ai_label=True)
    assert t.metadata["ai_disclosure"] == load_labels()["ai_metadata"]
    _, [t2] = plan(c, songs, ai_label=False)
    assert "ai_disclosure" not in t2.metadata
