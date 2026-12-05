"""T0.8: giọng FPT.AI (HTTP giả lập, không gọi thật, không dùng khóa thật)."""

import subprocess

import pytest

from app.services import voice
from app.utils import utils
from app.xvai import fptai_tts


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, content=b"", text=""):
        self.status_code = status_code
        self._json = json_data
        self.content = content
        self.text = text

    def json(self):
        return self._json


@pytest.fixture
def mp3_bytes(tmp_path):
    path = tmp_path / "x.mp3"
    subprocess.run([utils.get_ffmpeg_binary(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                    "-c:a", "libmp3lame", str(path)], check=True)
    return path.read_bytes()


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setenv("FPTAI_API_KEY", "khoa-gia")
    monkeypatch.setattr(fptai_tts.time, "sleep", lambda s: None)


def test_parse_voice():
    assert fptai_tts.parse_voice("fptai:banmai") == "banmai"
    assert fptai_tts.parse_voice("fptai: leminh-Male") == "leminh"


@pytest.mark.parametrize("rate, speed", [(1.0, "0"), (1.5, "3"), (0.5, "-3"), (1.2, "1"), (None, "0")])
def test_map_speed(rate, speed):
    assert fptai_tts.map_speed(rate) == speed


def test_goi_api_roi_cho_file_san_sang(cfg, monkeypatch, tmp_path, mp3_bytes):
    posted = {}

    def fake_post(url, data, headers, timeout):
        posted.update(url=url, data=data, headers=headers)
        return FakeResponse(json_data={"async": "https://s3.test/a.mp3", "error": 0,
                                       "message": "ok", "request_id": "r1"})

    gets = [FakeResponse(404), FakeResponse(403), FakeResponse(200, content=mp3_bytes)]
    monkeypatch.setattr(fptai_tts.requests, "post", fake_post)
    monkeypatch.setattr(fptai_tts.requests, "get", lambda url, timeout: gets.pop(0))
    out = tmp_path / "audio.mp3"
    sub_maker = fptai_tts.synthesize("Xin chào cả nhà. Mua ngay nhé!", "fptai:banmai", 1.0, str(out))
    assert posted["url"] == "https://api.fpt.ai/hmi/tts/v5"
    assert posted["data"] == "Xin chào cả nhà. Mua ngay nhé!".encode("utf-8")
    assert posted["headers"]["api_key"] == "khoa-gia"
    assert posted["headers"]["voice"] == "banmai"
    assert posted["headers"]["speed"] == "0"
    assert posted["headers"]["format"] == "mp3"
    assert out.read_bytes() == mp3_bytes
    assert sub_maker is not None and len(sub_maker.subs) == 2


def test_khong_co_khoa_thi_tra_none(monkeypatch, tmp_path):
    monkeypatch.delenv("FPTAI_API_KEY", raising=False)
    monkeypatch.setitem(fptai_tts.config._cfg, "fptai", {})
    called = []
    monkeypatch.setattr(fptai_tts.requests, "post", lambda *a, **k: called.append(1))
    assert fptai_tts.synthesize("Xin chào", "fptai:banmai", 1.0, str(tmp_path / "a.mp3")) is None
    assert called == []


def test_loi_api_tra_none_khong_lo_khoa(cfg, monkeypatch, tmp_path):
    logged = []
    monkeypatch.setattr(fptai_tts.logger, "error", logged.append)
    monkeypatch.setattr(fptai_tts.requests, "post", lambda *a, **k: FakeResponse(
        json_data={"error": 1, "message": "invalid api key"}))
    assert fptai_tts.synthesize("Xin chào", "fptai:banmai", 1.0, str(tmp_path / "a.mp3")) is None
    assert any("invalid api key" in m for m in logged)
    assert all("khoa-gia" not in m for m in logged)


def test_qua_5000_ky_tu_tra_none(cfg, monkeypatch, tmp_path):
    monkeypatch.setattr(fptai_tts.requests, "post", lambda *a, **k: pytest.fail("không được gọi"))
    assert fptai_tts.synthesize("a" * 5001, "fptai:banmai", 1.0, str(tmp_path / "a.mp3")) is None


def test_file_khong_san_sang_sau_thoi_han(cfg, monkeypatch, tmp_path):
    monkeypatch.setattr(fptai_tts.requests, "post", lambda *a, **k: FakeResponse(
        json_data={"async": "https://s3.test/a.mp3", "error": 0}))
    monkeypatch.setattr(fptai_tts.requests, "get", lambda url, timeout: FakeResponse(404))
    monkeypatch.setattr(fptai_tts, "POLL_TIMEOUT_SECONDS", 4)
    assert fptai_tts.synthesize("Xin chào", "fptai:banmai", 1.0, str(tmp_path / "a.mp3")) is None


def test_voice_chuyen_fptai_sang_module_xvai(monkeypatch, tmp_path):
    monkeypatch.setattr(fptai_tts, "synthesize", lambda text, voice_name, rate, voice_file: "ok")
    assert voice.is_azure_v1_voice("fptai:banmai") is False
    assert voice._single_tts("Xin chào", "fptai:banmai", 1.0, str(tmp_path / "a.mp3")) == "ok"
