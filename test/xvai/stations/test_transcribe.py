import shutil
import subprocess
import sys
import types
import unicodedata
from types import SimpleNamespace as NS

import pytest

from app.xvai.pipeline.context import JobContext
from app.xvai.stations import transcribe
from app.xvai.stations.transcribe import ModelMissingError, choose_model, load_model, run_transcribe


@pytest.fixture
def ctx(tmp_path):
    return JobContext.create(tmp_path / "jobs", inputs={})


@pytest.fixture(autouse=True)
def _clear_cache():
    load_model.cache_clear()
    yield
    load_model.cache_clear()


def _ingest(ctx, tmp_path, has_audio=True, kind="video"):
    src = tmp_path / ("noi.mp4" if kind == "video" else "anh.png")
    src.write_bytes(b"x")
    dst = ctx.temp_dir("ingest") / src.name
    shutil.copyfile(src, dst)
    item = {"path": ctx.relpath(dst), "kind": kind, "duration": 5.0, "width": 320, "height": 240,
            "fps": 30.0, "has_audio": has_audio, "source": "file", "original_name": src.name}
    ctx.data["ingest"] = {"media": [item], "rejected": []}
    return item


class FakeModel:
    def __init__(self, segments):
        self.segments = segments
        self.calls = []

    def transcribe(self, path, **kw):
        self.calls.append((path, kw))
        return iter(self.segments), NS(language="vi")


def seg(start, end, text, words):
    return NS(start=start, end=end, text=text, words=[NS(word=w, start=a, end=b) for w, a, b in words])


TWO = [
    seg(0.0, 1.2, " Giảm giá sốc", [(" Giảm", 0.0, 0.4), (" giá", 0.4, 0.7), (" sốc", 0.7, 1.2)]),
    seg(1.5, 2.5, " chốt đơn ngay", [(" chốt", 1.5, 1.9), (" đơn", 1.9, 2.1), (" ngay", 2.1, 2.5)]),
]


def use_fake(monkeypatch, model):
    monkeypatch.setattr(transcribe, "load_model", lambda *a, **k: model)


def test_segments_and_words_mapped(ctx, tmp_path, monkeypatch):
    item = _ingest(ctx, tmp_path)
    use_fake(monkeypatch, FakeModel(TWO))
    result = run_transcribe(ctx, {})
    segs = ctx.data["transcribe"]["segments"]
    assert result.fallback is None
    assert [s["text"] for s in segs] == ["Giảm giá sốc", "chốt đơn ngay"]
    assert segs[0]["src"] == item["path"] and segs[0]["start"] == 0.0 and segs[0]["end"] == 1.2
    assert segs[1]["words"][0] == {"w": "chốt", "start": 1.5, "end": 1.9}


def test_text_is_nfc(ctx, tmp_path, monkeypatch):
    _ingest(ctx, tmp_path)
    nfd = unicodedata.normalize("NFD", "Giảm giá")
    use_fake(monkeypatch, FakeModel([seg(0, 1, nfd, [(unicodedata.normalize("NFD", "Giảm"), 0, 0.5)])]))
    run_transcribe(ctx, {})
    s = ctx.data["transcribe"]["segments"][0]
    assert s["text"] == unicodedata.normalize("NFC", "Giảm giá") and s["words"][0]["w"] == "Giảm"


def test_initial_prompt_from_yaml(ctx, tmp_path, monkeypatch):
    _ingest(ctx, tmp_path)
    model = FakeModel(TWO)
    use_fake(monkeypatch, model)
    run_transcribe(ctx, {})
    _, kw = model.calls[0]
    conf = transcribe.load_config()
    assert kw["initial_prompt"] == conf["initial_prompt"] and "chốt đơn" in kw["initial_prompt"]
    assert kw["language"] == "vi" and kw["word_timestamps"] is True and kw["vad_filter"] is True


def test_model_choice_cpu_vs_gpu(monkeypatch):
    conf = transcribe.load_config()
    monkeypatch.setattr(transcribe, "_cuda_devices", lambda: 0)
    assert choose_model(conf) == ("small", "cpu", "int8")
    monkeypatch.setattr(transcribe, "_cuda_devices", lambda: 1)
    assert choose_model(conf) == ("large-v3", "cuda", "float16")


def test_missing_model_skips_with_note(ctx, tmp_path, monkeypatch):
    _ingest(ctx, tmp_path)

    def boom(*a, **k):
        raise ModelMissingError("chưa có model small")

    monkeypatch.setattr(transcribe, "load_model", boom)
    result = run_transcribe(ctx, {})
    assert result.fallback == "khong_chep_loi"
    assert ctx.data["transcribe"]["segments"] == []
    assert any("small" in n for n in result.notes)


def test_clip_without_audio_skipped(ctx, tmp_path, monkeypatch):
    _ingest(ctx, tmp_path, has_audio=False)
    monkeypatch.setattr(transcribe, "load_model", lambda *a, **k: pytest.fail("không cần model"))
    result = run_transcribe(ctx, {})
    assert ctx.data["transcribe"]["segments"] == [] and result.fallback is None


def test_load_model_local_dir_or_refuse_download(tmp_path, monkeypatch):
    made = []
    fake = types.ModuleType("faster_whisper")
    fake.WhisperModel = lambda path, device, compute_type: made.append((path, device, compute_type)) or "m"
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    monkeypatch.setattr(transcribe, "MODELS_DIR", tmp_path)
    with pytest.raises(ModelMissingError, match="whisper-small"):
        load_model("small", "cpu", "int8", allow_download=False)
    (tmp_path / "whisper-small").mkdir()
    (tmp_path / "whisper-small" / "model.bin").write_bytes(b"x")
    assert load_model("small", "cpu", "int8", allow_download=False) == "m"
    assert made == [(str(tmp_path / "whisper-small"), "cpu", "int8")]
    load_model.cache_clear()
    assert load_model("tiny", "cpu", "int8", allow_download=True) == "m"
    assert made[-1][0] == "tiny"  # cho phép tải: đưa tên để faster-whisper tự tải


def test_load_model_without_package(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    with pytest.raises(ModelMissingError, match="faster-whisper"):
        load_model("small", "cpu", "int8", allow_download=True)


@pytest.mark.parametrize("chosen,sent,recorded", [("auto", None, "vi"), ("en", "en", "en"), (None, "vi", "vi")])
def test_language_choice_sent_and_recorded(ctx, tmp_path, monkeypatch, chosen, sent, recorded):
    _ingest(ctx, tmp_path)
    model = FakeModel([NS(start=0, end=1, text="chào", words=[])])
    monkeypatch.setattr(transcribe, "load_model", lambda *a, **k: model)
    run_transcribe(ctx, {"language": chosen} if chosen else {})
    assert model.calls[0][1]["language"] == sent
    assert ctx.data["transcribe"]["language"] == recorded


@pytest.mark.ffmpeg
def test_long_video_is_transcribed_in_chunks_cut_at_silence(ctx, tmp_path, monkeypatch):
    """Một giờ livestream từng làm Whisper ăn hơn 4 GB RAM: chỉ đưa từng khúc, cắt ở chỗ im."""
    _ingest(ctx, tmp_path)
    item = ctx.data["ingest"]["media"][0]
    # 25 giây tiếng, im ở giây 8–9 và 17–18; khúc tối đa 10 giây.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "sine=duration=25,volume=0:enable='between(t,8,9)+between(t,17,18)'",
                    "-f", "lavfi", "-i", "color=size=90x160:rate=10:duration=25", str(ctx.resolve(item["path"]))], check=True)
    item["duration"] = 25.0
    monkeypatch.setitem(transcribe.load_config(), "chunk_seconds", 10)
    monkeypatch.setattr(transcribe, "CUT_WINDOW", 4)
    model = FakeModel([NS(start=0.5, end=1, text="chào", words=[NS(word="chào", start=0.5, end=1)])])
    monkeypatch.setattr(transcribe, "load_model", lambda *a, **k: model)
    assert run_transcribe(ctx, {}).notes == []
    lengths = [len(c[0]) / 16000 for c in model.calls]
    assert sum(lengths) == pytest.approx(25, abs=0.2) and max(lengths) <= 10  # không mất đoạn nào
    cuts = [lengths[0], lengths[0] + lengths[1]]
    assert 8 <= cuts[0] <= 9 and 17 <= cuts[1] <= 18
    segs = ctx.data["transcribe"]["segments"]
    assert [s["start"] for s in segs] == pytest.approx([0.5, cuts[0] + 0.5, cuts[1] + 0.5], abs=0.01)
    assert segs[1]["words"][0]["start"] == segs[1]["start"]
    assert not list(ctx.temp_dir("transcribe").glob("*.wav"))
