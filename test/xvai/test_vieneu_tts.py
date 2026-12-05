"""T0.7: giọng VieNeu-TTS v3 Turbo qua server chuẩn OpenAI (HTTP giả lập, không gọi mạng)."""

import pytest

from app.services import voice
from app.xvai import vieneu_tts

RATE = 48_000


class FakeResponse:
    def __init__(self, status_code=200, content=b"", headers=None, text=""):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}
        self.text = text


def _pcm(seconds: float) -> bytes:
    return b"\x00\x00" * int(RATE * seconds)


def test_get_voices_returns_nfc_ids_and_bearer(cfg, monkeypatch):
    seen = {}
    response = FakeResponse()
    response.json = lambda: {"voices": [{"id": "Tru\u0301c Ly"}, {"id": "Nam"}]}

    def fake_get(url, headers, timeout):
        seen.update(url=url, headers=headers, timeout=timeout)
        return response

    monkeypatch.setitem(vieneu_tts.config._cfg["vieneu"], "api_key", "test-key")
    monkeypatch.setattr(vieneu_tts.requests, "get", fake_get)

    assert vieneu_tts.get_voices() == ["vieneu:Trúc Ly", "vieneu:Nam"]
    assert seen == {
        "url": "http://vieneu.test:8000/v1/voices",
        "headers": {"Authorization": "Bearer test-key"},
        "timeout": 5,
    }


def test_get_voices_network_error_falls_back(cfg, monkeypatch):
    warnings = []
    monkeypatch.setattr(vieneu_tts.requests, "get", lambda *a, **k: (_ for _ in ()).throw(
        vieneu_tts.requests.ConnectionError("private URL details")))
    monkeypatch.setattr(vieneu_tts.logger, "warning", warnings.append)

    assert vieneu_tts.get_voices() == ["vieneu:Trúc Ly"]
    assert warnings and "ConnectionError" in warnings[0]
    assert "private URL details" not in warnings[0]


def test_get_voices_server_error_falls_back(cfg, monkeypatch):
    monkeypatch.setattr(vieneu_tts.requests, "get", lambda *a, **k: FakeResponse(500))

    assert vieneu_tts.get_voices() == ["vieneu:Trúc Ly"]


def test_get_voices_without_fallback_returns_empty_on_failure(cfg, monkeypatch):
    monkeypatch.setattr(vieneu_tts.requests, "get", lambda *a, **k: FakeResponse(500))

    assert vieneu_tts.get_voices(fallback=False) == []


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setitem(vieneu_tts.config._cfg, "vieneu", {
        "base_url": "http://vieneu.test:8000/", "model": "vieneu-v3-turbo", "api_key": "",
    })
    monkeypatch.setattr(vieneu_tts.time, "sleep", lambda s: None)


def test_parse_voice():
    assert vieneu_tts.parse_voice("vieneu:Ngọc Linh") == "Ngọc Linh"
    assert vieneu_tts.parse_voice("vieneu: Thái Sơn-Male ") == "Thái Sơn"
    assert vieneu_tts.parse_voice("vieneu:") == ""


def test_moi_cau_mot_request_dung_url_va_payload(cfg, monkeypatch, tmp_path):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, headers))
        return FakeResponse(content=_pcm(1.0 if "một" in json["input"] else 0.5))

    monkeypatch.setattr(vieneu_tts.requests, "post", fake_post)
    out = tmp_path / "audio.mp3"
    sub_maker = vieneu_tts.synthesize("Câu thứ một. Câu hai!", "vieneu:Ngọc Linh", str(out))
    assert [c[1]["input"] for c in calls] == ["Câu thứ một", "Câu hai"]
    url, payload, headers = calls[0]
    assert url == "http://vieneu.test:8000/v1/audio/speech"
    assert payload == {
        "model": "vieneu-v3-turbo", "voice": "Ngọc Linh", "input": "Câu thứ một",
        "response_format": "pcm", "sample_rate": RATE,
    }
    assert "Authorization" not in headers
    # Mốc từng câu nối tiếp nhau (đơn vị 100 ns), có khoảng nghỉ giữa câu
    assert sub_maker.subs == ["Câu thứ một", "Câu hai"]
    (s1, e1), (s2, e2) = sub_maker.offset
    assert s1 == 0 and e1 == 10_000_000
    assert s2 == e1 + int(vieneu_tts.SENTENCE_GAP_SECONDS * 1e7)
    assert e2 - s2 == 5_000_000
    duration = voice.get_audio_duration(str(out))
    assert abs(duration - (1.5 + vieneu_tts.SENTENCE_GAP_SECONDS)) < 0.1


def test_429_cho_retry_after_roi_thu_lai(cfg, monkeypatch, tmp_path):
    responses = [FakeResponse(429, headers={"Retry-After": "2"}), FakeResponse(content=_pcm(0.3))]
    slept = []
    monkeypatch.setattr(vieneu_tts.time, "sleep", slept.append)
    monkeypatch.setattr(vieneu_tts.requests, "post", lambda *a, **k: responses.pop(0))
    assert vieneu_tts.synthesize("Xin chào", "vieneu:Ngọc Linh", str(tmp_path / "a.mp3"))
    assert slept == [2.0]


def test_loi_400_tra_none_va_bao_ro(cfg, monkeypatch, tmp_path):
    errors = []
    monkeypatch.setattr(vieneu_tts.logger, "error", errors.append)
    monkeypatch.setattr(
        vieneu_tts.requests, "post",
        lambda *a, **k: FakeResponse(400, text='{"error": "unknown voice"}'),
    )
    assert vieneu_tts.synthesize("Xin chào", "vieneu:Không Có", str(tmp_path / "a.mp3")) is None
    assert any("400" in e and "unknown voice" in e for e in errors)
    assert not (tmp_path / "a.mp3").exists()


def test_co_api_key_thi_gui_bearer(cfg, monkeypatch, tmp_path):
    monkeypatch.setitem(vieneu_tts.config._cfg["vieneu"], "api_key", "khoa-thu")
    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(headers)
        return FakeResponse(content=_pcm(0.2))

    monkeypatch.setattr(vieneu_tts.requests, "post", fake_post)
    vieneu_tts.synthesize("Xin chào", "vieneu:Ngọc Linh", str(tmp_path / "a.mp3"))
    assert seen["Authorization"] == "Bearer khoa-thu"


def test_voice_chuyen_vieneu_sang_module_xvai(monkeypatch, tmp_path):
    called = {}
    monkeypatch.setattr(
        vieneu_tts, "synthesize",
        lambda text, voice_name, voice_file: called.update(text=text, voice=voice_name) or "ok",
    )
    assert voice.is_azure_v1_voice("vieneu:Ngọc Linh") is False
    assert voice._single_tts("Xin chào", "vieneu:Ngọc Linh", 1.0, str(tmp_path / "a.mp3")) == "ok"
    assert called == {"text": "Xin chào", "voice": "vieneu:Ngọc Linh"}


def test_dung_ffmpeg_cua_repo_goc(cfg, monkeypatch, tmp_path):
    """CI và máy Windows có thể không có ffmpeg trong PATH: dùng utils.get_ffmpeg_binary()."""
    seen = {}

    def fake_run(command, **kwargs):
        seen["bin"] = command[0]
        open(command[-1], "wb").close()

    monkeypatch.setattr(vieneu_tts.utils, "get_ffmpeg_binary", lambda: "/opt/ffmpeg-rieng")
    monkeypatch.setattr(vieneu_tts.subprocess, "run", fake_run)
    assert vieneu_tts._write_mp3(_pcm(0.1), str(tmp_path / "a.mp3"))
    assert seen["bin"] == "/opt/ffmpeg-rieng"
