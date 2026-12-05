import shutil
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import yaml

from app.xvai.pipeline.context import JobContext
from app.xvai.stations import caption
from app.xvai.stations.caption import lines_for_sentence, run_caption
from app.xvai.stations.transcribe import ModelMissingError

DATA = Path(__file__).resolve().parents[1] / "data" / "cau_ban_hang.yaml"


def _ctx_with_tts(tmp_path, sentences):
    """sentences: [(id, text, start, end)] cho một phiên bản."""
    c = JobContext.create(tmp_path / "jobs", inputs={})
    work = c.temp_dir("tts")
    sents, timeline = [], []
    for sid, text, start, end in sentences:
        wav = work / f"{sid}.wav"
        wav.write_bytes(b"x")
        sents.append({"id": sid, "text": text, "tts_text": text, "audio": c.relpath(wav),
                      "duration": end - start, "voice_used": "x"})
        timeline.append({"id": sid, "start": start, "end": end})
    c.data["tts"] = {"sentences": sents,
                     "variants": [{"variant": 1, "voice": "v.wav", "duration": sentences[-1][3], "timeline": timeline}]}
    return c


def test_lines_max_26_chars_no_compound_split():
    data = yaml.safe_load(DATA.read_text("utf-8"))
    compounds = {c.lower() for c in data["tu_ghep"]}
    for text in data["cau"]:
        lines = lines_for_sentence(text, 0.0, 5.0)
        assert " ".join(line["text"] for line in lines) == " ".join(text.split())
        assert all(len(line["text"]) <= 26 for line in lines)
        for upper, lower in zip(lines, lines[1:]):
            pair = f"{upper['text'].split()[-1]} {lower['text'].split()[0]}".lower().strip(",.!?")
            assert pair not in compounds, (text, pair)


def test_words_inside_lines():
    lines = lines_for_sentence("Hôm nay shop xả kho áo thun cotton giá chỉ 199k một cái", 2.0, 7.0)
    assert lines[0]["start"] == 2.0 and lines[-1]["end"] == 7.0
    for line in lines:
        assert [w["w"] for w in line["words"]] == line["text"].split()
        assert line["words"][0]["start"] == line["start"] and line["words"][-1]["end"] == line["end"]


def test_station_syllable_default(tmp_path):
    c = _ctx_with_tts(tmp_path, [("hook_1", "Đừng mua áo khi chưa xem video này", 0.0, 2.5),
                                 ("cta", "Bấm giỏ hàng nhé!", 2.65, 3.8)])
    result = run_caption(c, {})
    v = c.data["caption"]["variants"][0]
    assert v["variant"] == 1 and c.data["caption"]["align"] == "syllable" and result.fallback is None
    assert v["lines"][-1]["text"] == "Bấm giỏ hàng nhé!" and v["lines"][-1]["end"] == 3.8


class FakeWhisper:
    def __init__(self, words):
        self.words = words
        self.calls = 0

    def transcribe(self, path, **kw):
        self.calls += 1
        seg = NS(words=[NS(word=w, start=a, end=b) for w, a, b in self.words])
        return iter([seg]), NS()


def test_whisper_alignment_maps_to_original_words(tmp_path, monkeypatch):
    c = _ctx_with_tts(tmp_path, [("body_1", "Giá chỉ 199k thôi.", 1.0, 3.0)])
    fake = FakeWhisper([(" Giá", 0.0, 0.3), (" chỉ", 0.3, 0.5), (" 199.000", 0.5, 1.6), (" thôi.", 1.6, 2.0)])
    monkeypatch.setattr(caption, "_whisper_model", lambda: fake)
    result = run_caption(c, {"align": "whisper"})
    [line] = c.data["caption"]["variants"][0]["lines"]
    assert line["text"] == "Giá chỉ 199k thôi."
    assert [w["w"] for w in line["words"]] == ["Giá", "chỉ", "199k", "thôi."]
    assert line["words"][2]["start"] == pytest.approx(1.5) and line["words"][2]["end"] == pytest.approx(2.6)
    assert c.data["caption"]["align"] == "whisper" and result.fallback is None


def test_whisper_mismatch_falls_back_to_syllable(tmp_path, monkeypatch):
    c = _ctx_with_tts(tmp_path, [("body_1", "Giá chỉ 199k thôi.", 1.0, 3.0)])
    fake = FakeWhisper([(" Giá", 0.0, 0.3), (" chỉ", 0.3, 0.5), (" một", 0.5, 0.7), (" trăm", 0.7, 2.0)][:3])
    monkeypatch.setattr(caption, "_whisper_model", lambda: fake)
    result = run_caption(c, {"align": "whisper"})
    words = c.data["caption"]["variants"][0]["lines"][0]["words"]
    assert words[0]["start"] == 1.0 and words[-1]["end"] == 3.0
    assert result.notes and result.fallback == "syllable"


def test_whisper_model_missing_falls_back(tmp_path, monkeypatch):
    c = _ctx_with_tts(tmp_path, [("cta", "Mua ngay", 0.0, 1.0)])

    def boom():
        raise ModelMissingError("chưa có model")

    monkeypatch.setattr(caption, "_whisper_model", boom)
    result = run_caption(c, {"align": "whisper"})
    assert result.fallback == "syllable" and c.data["caption"]["align"] == "syllable"


def test_whisper_called_once_per_sentence(tmp_path, monkeypatch):
    c = _ctx_with_tts(tmp_path, [("body_1", "Mua ngay", 0.0, 1.0)])
    c.data["tts"]["variants"].append(dict(c.data["tts"]["variants"][0], variant=2))
    fake = FakeWhisper([(" Mua", 0.0, 0.4), (" ngay", 0.4, 0.9)])
    monkeypatch.setattr(caption, "_whisper_model", lambda: fake)
    run_caption(c, {"align": "whisper"})
    assert fake.calls == 1 and len(c.data["caption"]["variants"]) == 2


def test_bad_align_rejected(tmp_path):
    from app.xvai.pipeline.station import StationError
    c = _ctx_with_tts(tmp_path, [("cta", "Mua ngay", 0.0, 1.0)])
    with pytest.raises(StationError):
        run_caption(c, {"align": "abc"})


@pytest.mark.ffmpeg
def test_end_drift_under_150ms(tmp_path, monkeypatch):
    import subprocess

    from app.xvai.stations import tts as tts_station
    from app.xvai.stations.tts import measure_duration, run_tts

    def fake(text, voice_name, voice_rate, voice_file, **kw):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"sine=frequency=300:sample_rate=24000:duration={len(text) / 15:.3f}", voice_file],
                       check=True)
        return object()

    monkeypatch.setattr(tts_station.voice, "tts", fake)
    monkeypatch.setattr(tts_station.voice, "parse_voice_name", lambda v: v)
    from app.xvai.stations.script import template_script
    c = JobContext.create(tmp_path / "jobs", inputs={})
    c.data["script"] = template_script("Áo thun cotton", "199k", ["mát"], 1, None, seed=1, duration=30).model_dump()
    run_tts(c, {"voice": "vieneu:Trúc Ly"})
    run_caption(c, {})
    wav = c.resolve(c.data["tts"]["variants"][0]["voice"])
    total = measure_duration(wav)
    assert total > 20
    last = c.data["caption"]["variants"][0]["lines"][-1]["words"][-1]["end"]
    assert abs(total - last) <= 0.15
    shutil.rmtree(c.job_dir)
