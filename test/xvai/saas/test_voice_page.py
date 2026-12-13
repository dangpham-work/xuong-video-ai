"""T6.8: trang Giọng đọc (Figma khung 11): thông tin giọng, nghe thử, đặt giọng mặc định."""

import uuid
from pathlib import Path

import pytest

from app.xvai.saas.models import ShopProfile


@pytest.fixture
def client(shops, monkeypatch):
    from app.services import voice
    from app.xvai import vieneu_tts
    from app.xvai.saas import routes_shop, routes_voices, voice_preview

    shops.app.include_router(routes_voices.router)
    shops.app.include_router(routes_shop.router)
    monkeypatch.setattr(vieneu_tts, "get_voices", lambda **kw: ["vieneu:Trúc Ly", "vieneu:Thùy Dung", "vieneu:Lạ"])
    calls = []

    def fake_tts(text, voice_name, voice_rate, voice_file, **kw):
        calls.append((text, voice_name, voice_rate))
        Path(voice_file).write_bytes(b"ID3fake-mp3")
        return object()

    monkeypatch.setattr(voice, "tts", fake_tts)
    voice_preview.limiter.reset()
    shops.tts_calls = calls
    return shops


def url(c, tail=""):
    return f"/api/app/w/{c.wid}/voices{tail}"


def test_builtin_voices_have_gender_and_region(client):
    body = client.a.get(url(client.a)).json()
    by = {v["name"]: v for v in body["builtin"]}
    assert by["Trúc Ly"]["gender"] == "nu" and by["Trúc Ly"]["region"] == "bac"
    assert by["Thùy Dung"]["region"] == "nam"
    assert by["Lạ"]["region"] is None
    assert body["sample_text"].startswith("Áo này giá 199k")


def test_preview_reads_normalized_text(client):
    r = client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "Giá 199k", "speed": 1.1})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "audio/mpeg" and r.content.startswith(b"ID3")
    text, voice_name, rate = client.tts_calls[0]
    assert "một trăm chín mươi chín nghìn" in text and rate == 1.1


def test_preview_limits(client, monkeypatch):
    from app.xvai.saas import voice_preview

    assert client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "a" * 601}).status_code == 422
    assert client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": " "}).status_code == 422
    assert client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "a", "speed": 3}).status_code == 422
    assert client.a.post(url(client.a, "/preview"),
                         json={"voice": f"rieng:{uuid.uuid4()}", "text": "a"}).status_code == 422
    monkeypatch.setitem(voice_preview.settings()["preview"], "per_hour", 1)
    voice_preview.limiter.reset()
    assert client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "a"}).status_code == 200
    r = client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "a"})
    assert r.status_code == 429


def test_preview_tts_down_is_503(client, monkeypatch):
    from app.services import voice

    monkeypatch.setattr(voice, "tts", lambda **kw: None)
    r = client.a.post(url(client.a, "/preview"), json={"voice": "vieneu:Trúc Ly", "text": "Chào"})
    assert r.status_code == 503


def test_set_default_voice(client, db):
    r = client.a.put(f"/api/app/w/{client.a.wid}/shop/default-voice", json={"voice": "vieneu:Thùy Dung"})
    assert r.status_code == 200, r.text
    assert db.get(ShopProfile, uuid.UUID(client.a.wid)).default_voice == "vieneu:Thùy Dung"
    bad = client.a.put(f"/api/app/w/{client.a.wid}/shop/default-voice", json={"voice": f"rieng:{uuid.uuid4()}"})
    assert bad.status_code == 422
