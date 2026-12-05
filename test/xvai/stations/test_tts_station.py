import subprocess

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError
from app.xvai.stations import tts as tts_station
from app.xvai.stations.tts import measure_duration, run_tts

SCRIPT = {
    "hooks": ["Hook một nè", "Hook hai nè bạn ơi", "Hook ba"],
    "body": ["Câu thân bài thứ nhất.", "Giá chỉ 199k thôi.", "Câu thân bài thứ ba nhé."],
    "cta": "Bấm giỏ hàng nhé!",
    "caption": "x", "hashtags": ["#a", "#b", "#c"], "source": "mau",
}


@pytest.fixture
def ctx(tmp_path):
    c = JobContext.create(tmp_path / "jobs", inputs={})
    c.data["script"] = dict(SCRIPT)
    return c


@pytest.fixture
def fake_tts(monkeypatch):
    """Giọng giả: sine dài len(text)/15 giây, ghi mp3 như Edge."""
    calls = []

    def fake(text, voice_name, voice_rate, voice_file, voice_volume=1.0, **kw):
        calls.append({"text": text, "voice": voice_name, "rate": voice_rate})
        if voice_name in fake.broken:
            return None
        seconds = max(0.3, len(text) / 15)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"sine=frequency=300:sample_rate=24000:duration={seconds:.3f}", voice_file], check=True)
        return object()

    fake.broken = set()
    monkeypatch.setattr(tts_station.voice, "tts", fake)
    monkeypatch.setattr(tts_station.voice, "parse_voice_name", lambda v: v)
    return calls, fake


pytestmark = pytest.mark.ffmpeg


def test_each_sentence_one_file(ctx, fake_tts):
    run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    sents = ctx.data["tts"]["sentences"]
    assert [s["id"] for s in sents] == ["hook_1", "hook_2", "hook_3", "body_1", "body_2", "body_3", "cta"]
    for s in sents:
        path = ctx.resolve(s["audio"])
        assert path.is_file() and s["audio"].startswith("workspace_temp/tts/")
        assert s["duration"] == pytest.approx(measure_duration(path), abs=1e-3)


def test_body_and_cta_synthesized_once_for_all_variants(ctx, fake_tts):
    calls, _ = fake_tts
    run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    assert len(calls) == 3 + 3 + 1
    assert len(ctx.data["tts"]["variants"]) == 3


def test_variant_timeline_is_contiguous_with_gaps(ctx, fake_tts):
    run_tts(ctx, {"voice": "vieneu:Trúc Ly", "gap": 0.2})
    v = ctx.data["tts"]["variants"][1]
    ids = [x["id"] for x in v["timeline"]]
    assert ids == ["hook_2", "body_1", "body_2", "body_3", "cta"]
    for a, b in zip(v["timeline"], v["timeline"][1:]):
        assert b["start"] == pytest.approx(a["end"] + 0.2, abs=1e-3)
    assert v["timeline"][0]["start"] == 0


def test_variant_duration_matches_wav(ctx, fake_tts):
    run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    for v in ctx.data["tts"]["variants"]:
        real = measure_duration(ctx.resolve(v["voice"]))
        assert v["duration"] == pytest.approx(real, abs=0.02)
        assert v["timeline"][-1]["end"] == pytest.approx(real, abs=0.02)
        assert v["voice"].endswith(f"voice_v{v['variant']}.wav")


def test_tts_text_normalized_subtitle_keeps_original(ctx, fake_tts):
    calls, _ = fake_tts
    run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    s = next(x for x in ctx.data["tts"]["sentences"] if x["id"] == "body_2")
    assert s["text"] == "Giá chỉ 199k thôi." and "199k" not in s["tts_text"]
    assert "một trăm chín mươi chín nghìn" in s["tts_text"]
    assert any("một trăm chín mươi chín nghìn" in c["text"] for c in calls)


def test_fallback_voice_used_when_first_fails(ctx, fake_tts, monkeypatch):
    calls, fake = fake_tts
    fake.broken.add("vieneu:Trúc Ly")
    monkeypatch.setattr(tts_station, "fallback_voices", lambda v: ["vi-VN-HoaiMyNeural-Female", "none"])
    result = run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    assert {s["voice_used"] for s in ctx.data["tts"]["sentences"]} == {"vi-VN-HoaiMyNeural-Female"}
    assert result.fallback == "giong_du_phong"


def test_all_voices_fail_gives_silence_with_note(ctx, fake_tts, monkeypatch):
    calls, fake = fake_tts
    fake.broken.update({"vieneu:Trúc Ly", "vi-VN-HoaiMyNeural-Female"})
    monkeypatch.setattr(tts_station, "fallback_voices", lambda v: ["vi-VN-HoaiMyNeural-Female", "none"])
    result = run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    assert result.fallback == "khong_giong" and result.notes
    cta = next(x for x in ctx.data["tts"]["sentences"] if x["id"] == "cta")
    assert cta["voice_used"] == "none"
    assert cta["duration"] == pytest.approx(len(SCRIPT["cta"]) / 15, abs=0.01)


def test_rate_out_of_range_rejected(ctx, fake_tts):
    with pytest.raises(StationError):
        run_tts(ctx, {"rate": 1.5})


def test_missing_script_rejected(tmp_path, fake_tts):
    c = JobContext.create(tmp_path / "j2", inputs={})
    with pytest.raises(StationError):
        run_tts(c, {})


def test_failed_voice_not_retried_for_every_sentence(ctx, fake_tts, monkeypatch):
    # Lỗi đã gặp: VieNeu tắt, mỗi câu lại thử VieNeu rồi chờ hết timeout (10 câu = 6 phút).
    calls, fake = fake_tts
    fake.broken.add("vieneu:Trúc Ly")
    monkeypatch.setattr(tts_station, "fallback_voices", lambda v: ["vi-VN-HoaiMyNeural-Female", "none"])
    run_tts(ctx, {"voice": "vieneu:Trúc Ly"})
    assert sum(c["voice"] == "vieneu:Trúc Ly" for c in calls) == 1
    assert sum(c["voice"] == "vi-VN-HoaiMyNeural-Female" for c in calls) == 7
