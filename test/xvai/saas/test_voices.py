"""T3.10: giọng riêng. Cần câu đồng ý, không lẫn giữa các shop, luôn có nhãn AI."""

import json
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest

from app.xvai import vieneu_tts, voice_clone
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError
from app.xvai.saas.models import Job, Voice, Workspace
from app.xvai.stations import transcribe

SAID = "Tôi đồng ý cho Xưởng Video AI dùng giọng của tôi để đọc video."


@pytest.fixture
def heard(monkeypatch):
    """Whisper giả: đổi `heard["text"]` để đổi lời chép được."""
    box = {"text": SAID}
    model = NS(transcribe=lambda *a, **k: ([NS(text=box["text"])], None))
    monkeypatch.setattr(transcribe, "load_model", lambda *a, **k: model)
    return box


@pytest.fixture
def shops(app_client, db, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import routes_jobs, routes_voices

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: None)
    monkeypatch.setattr(vieneu_tts, "get_voices", lambda: ["vieneu:Trúc Ly"])
    out = []
    for name in ("a", "b"):
        c = app_client()
        c.app.include_router(routes_jobs.router)
        c.app.include_router(routes_voices.router)
        c.post("/api/app/auth/register", json={"email": f"giong-{name}@vidu.vn", "password": "mat-khau-thu-123"})
        wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
        ws = db.get(Workspace, uuid.UUID(wid))  # tạo video cần gói còn hạn (T4.1)
        ws.plan_id, ws.plan_expires_at = "tron_goi_khoi_dau", datetime.now(UTC) + timedelta(days=30)
        db.flush()
        out.append((c, wid))
    return NS(a=out[0], b=out[1], root=tmp_path / "jobs")


def _record(path, seconds=5):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=duration={seconds}", str(path)], check=True)
    return path


def _add(shop, path, name="Giọng chị Lan", consent="true"):
    client, wid = shop
    with open(path, "rb") as fh:
        return client.post(f"/api/app/w/{wid}/voices", data={"name": name, "consent": consent},
                           files={"file": ("ghi am.m4a", fh, "audio/mp4")})


@pytest.mark.ffmpeg
def test_add_list_delete(shops, heard, tmp_path, db):
    r = _add(shops.a, _record(tmp_path / "s.mp3", 12))
    assert r.status_code == 201, r.text
    client, wid = shops.a
    sample = shops.root / wid / "voices" / f"{r.json()['id']}.wav"
    assert 7.9 < (sample.stat().st_size - 44) / 48000 < 8.1  # cắt còn 8 giây
    assert db.query(Voice).one().consent_heard == SAID
    listed = client.get(f"/api/app/w/{wid}/voices").json()
    assert listed["own"][0]["value"] == f"rieng:{r.json()['id']}" and listed["builtin"][0]["name"] == "Trúc Ly"
    assert client.delete(f"/api/app/w/{wid}/voices/{r.json()['id']}").status_code == 204
    assert not sample.exists() and db.query(Voice).count() == 0


@pytest.mark.ffmpeg
def test_rejects_without_consent(shops, heard, tmp_path, db):
    good = _record(tmp_path / "s.mp3")
    assert _add(shops.a, good, consent="false").status_code == 422
    heard["text"] = "Hôm nay shop giảm giá năm mươi phần trăm"
    r = _add(shops.a, good)
    assert r.status_code == 422 and "câu đồng ý" in r.json()["detail"]
    assert db.query(Voice).count() == 0 and not (shops.root / shops.a[1] / "voices").exists()


@pytest.mark.parametrize("text,ok", [
    # Lời Whisper small chép thật từ 3 giọng VieNeu đọc câu đồng ý.
    ("Tôi đồng ý cho sưởng video AI dùng dọn của tôi để đọc video.", True),
    ("tôi đồng ý cho sượng video AI dung dòng của tôi để đọc video.", True),
    ("Tôi đồng ý tra sướng video AI dùng dòng của tôi để đọc video.", True),
    ("Tôi không đồng ý cho xưởng video AI dùng giọng của tôi để đọc video.", False),
    ("Đọc giá của tôi đi, shop đồng ý giảm liền", False),
    ("Tôi đồng ý mua áo này", False),
    ("", False),
])
def test_consent_sentence(text, ok):
    assert voice_clone._is_consent(text) is ok

@pytest.mark.ffmpeg
def test_refuses_when_consent_cannot_be_checked(shops, monkeypatch, tmp_path, db):
    def missing(*a, **k):
        raise transcribe.ModelMissingError("không có model")

    monkeypatch.setattr(transcribe, "load_model", missing)
    assert _add(shops.a, _record(tmp_path / "s.mp3")).status_code == 503
    assert db.query(Voice).count() == 0


@pytest.mark.ffmpeg
def test_rejects_short_fake_and_playlist_files(shops, heard, tmp_path):
    assert "quá ngắn" in _add(shops.a, _record(tmp_path / "s.mp3", 1)).json()["detail"]
    secret = _record(tmp_path / "bi-mat.wav")
    playlist = tmp_path / "x.m3u8"
    playlist.write_text(f"#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\nfile://{secret}\n#EXT-X-ENDLIST\n")
    concat = tmp_path / "x.txt"
    concat.write_text(f"ffconcat version 1.0\nfile '{secret}'\n")
    for bad in (playlist, concat):
        assert _add(shops.a, bad).status_code == 422


@pytest.mark.ffmpeg
def test_limit_per_workspace(shops, heard, tmp_path, monkeypatch):
    monkeypatch.setitem(voice_clone.settings(), "max_per_workspace", 1)
    path = _record(tmp_path / "s.mp3")
    assert [_add(shops.a, path).status_code for _ in range(2)] == [201, 409]


@pytest.mark.ffmpeg
def test_other_shop_cannot_see_delete_or_use(shops, heard, tmp_path, db):
    vid = _add(shops.a, _record(tmp_path / "s.mp3")).json()["id"]
    client, wid = shops.b
    assert client.get(f"/api/app/w/{wid}/voices").json()["own"] == []
    assert client.delete(f"/api/app/w/{wid}/voices/{vid}").status_code == 404
    assert client.get(f"/api/app/w/{shops.a[1]}/voices").status_code == 404
    clip = tmp_path / "c.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=90x160:duration=1", str(clip)], check=True)
    for voice in (f"rieng:{vid}", f"vieneu:rieng-{vid}", f" VieNeu: RIENG-{vid}", "rieng:../../x"):
        inputs = {"product_name": "Áo", "highlights": "Mát", "voice": voice}
        with open(clip, "rb") as fh:
            r = client.post(f"/api/app/w/{wid}/jobs", data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs)},
                            files={"clips": ("c.mp4", fh, "video/mp4")})
        assert r.status_code == 422 and "voice" in r.json()["errors"], (voice, r.text)
    assert db.query(Job).count() == 0


def test_job_uses_own_voice_and_forces_label(tmp_path, monkeypatch):
    voices = tmp_path / "voices"
    voices.mkdir()
    vid = "0b4cb6f0-c42f-4b66-af02-d7d964af2cd3"
    (voices / f"{vid}.wav").write_bytes(b"x")
    ctx = JobContext.create(tmp_path, {}, recipe_id="ban_hang_tu_clip")
    sent = []
    monkeypatch.setattr(vieneu_tts, "add_voice", lambda name, path: sent.append((name, path.name)))
    assert voice_clone.resolve(ctx, f"rieng:{vid}") == f"vieneu:rieng-{vid}"
    assert sent == [(f"rieng-{vid}", f"{vid}.wav")] and ctx.data["ai_flags"]["reasons"]
    assert voice_clone.resolve(ctx, "vieneu:Trúc Ly") == "vieneu:Trúc Ly" and len(sent) == 1
    with pytest.raises(StationError):
        voice_clone.resolve(ctx, f"vieneu:rieng-{vid}")


def test_private_voices_hidden_from_public_list(monkeypatch):
    data = {"object": "list", "data": [{"id": "Trúc Ly"}, {"id": "rieng-abc"}]}  # dạng server thật trả
    monkeypatch.setattr(vieneu_tts.requests, "get", lambda *a, **k: NS(status_code=200, json=lambda: data))
    assert vieneu_tts.get_voices() == ["vieneu:Trúc Ly"]
