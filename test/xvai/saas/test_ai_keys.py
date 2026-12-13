"""T4.5: khóa AI của khách. Mã hóa, chỉ chủ shop sửa, không lọt ra ngoài, gói Tự có khóa không chạm khóa của Xưởng."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS

import pytest
from loguru import logger
from sqlalchemy import select

from app.xvai.pipeline.context import JobContext
from app.xvai.saas import ai_keys
from app.xvai.saas.models import AiKey, Membership, User, Wallet, Workspace

FAKE_KEY = "AIzaSyTHU-khoa-gia-0123456789abcdefWXYZ"
OPENAI_KEY = "sk-proj-khoagia0123456789abcdefghijklmnopQRST"


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setenv("XVAI_KEYS_SECRET", "bi-mat-thu-nghiem-dai-hon-32-ky-tu-0123456789")


@pytest.fixture
def checker(monkeypatch):
    """Giả lập lần gọi thử khóa: không gọi mạng; `checker.reply` là lỗi (chuỗi) hoặc None nếu khóa tốt."""
    state = NS(reply=None, calls=[])

    def fake(provider, key):
        state.calls.append((provider, key))
        return state.reply

    monkeypatch.setattr(ai_keys, "_try_key", fake)
    return state


@pytest.fixture
def shops(app_client, db, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai.saas import routes_ai_keys, routes_jobs

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: None)
    out = []
    for name in ("a", "b"):
        c = app_client()
        c.app.include_router(routes_jobs.router)
        c.app.include_router(routes_ai_keys.router)
        c.post("/api/app/auth/register", json={"email": f"khoa-{name}@vidu.vn", "password": "mat-khau-thu-123"})
        wid = c.get("/api/app/auth/me").json()["workspaces"][0]["id"]
        ws = db.get(Workspace, uuid.UUID(wid))
        ws.plan_id, ws.plan_expires_at = "tu_khoa_khoi_dau", datetime.now(UTC) + timedelta(days=30)
        db.get(Wallet, ws.id).balance = 100
        db.flush()
        out.append((c, wid))
    return NS(a=out[0], b=out[1], root=tmp_path / "jobs")


# --- mã hóa -----------------------------------------------------------------------------------------

def test_encrypt_roundtrip_and_ciphertext_hides_key():
    token = ai_keys.encrypt(FAKE_KEY)
    assert FAKE_KEY not in token and FAKE_KEY[-8:] not in token
    assert ai_keys.decrypt(token) == FAKE_KEY


def test_missing_secret_refuses(monkeypatch):
    monkeypatch.delenv("XVAI_KEYS_SECRET")
    with pytest.raises(ai_keys.KeysUnavailable):
        ai_keys.encrypt(FAKE_KEY)


def test_short_secret_refuses(monkeypatch):
    monkeypatch.setenv("XVAI_KEYS_SECRET", "ngan")
    with pytest.raises(ai_keys.KeysUnavailable):
        ai_keys.encrypt(FAKE_KEY)


def test_redact_hides_key_and_common_key_shapes():
    text = f"lỗi 401 với {FAKE_KEY} và sk-proj-abc123def456ghi789 và AIzaSyABCDEFGHIJKLMNOPQRSTUV0123456789"
    out = ai_keys.redact(text, FAKE_KEY)
    assert FAKE_KEY not in out and "sk-proj-abc123" not in out and "AIzaSyABCDEF" not in out


def test_app_config_uses_fixed_provider_and_no_custom_url():
    conf = ai_keys.app_config("openai", OPENAI_KEY)
    assert conf["llm_provider"] == "openai" and conf["openai_api_key"] == OPENAI_KEY
    assert not conf.get("openai_base_url")  # địa chỉ cố định của nhà cung cấp, chống SSRF


# --- route ------------------------------------------------------------------------------------------

def test_empty_view(shops):
    c, wid = shops.a
    body = c.get(f"/api/app/w/{wid}/ai-key").json()
    assert body["key"] is None and body["own_ai_key"] is True
    assert [p["id"] for p in body["providers"]] == ["gemini", "openai"]


def test_save_checks_then_stores_encrypted_and_shows_last4_only(shops, checker, db):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": f"  {FAKE_KEY} "})
    assert r.status_code == 200, r.text
    assert FAKE_KEY not in r.text and r.json()["key"] == {"provider": "gemini", "last4": "WXYZ",
                                                          "updated_at": r.json()["key"]["updated_at"]}
    assert checker.calls == [("gemini", FAKE_KEY)]
    row = db.get(AiKey, uuid.UUID(wid))
    assert row.key_enc != FAKE_KEY and FAKE_KEY not in row.key_enc
    assert FAKE_KEY not in c.get(f"/api/app/w/{wid}/ai-key").text


def test_bad_key_not_saved_and_error_hides_key(shops, checker, db):
    c, wid = shops.a
    checker.reply = f"API key not valid: {FAKE_KEY}"
    r = c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    assert r.status_code == 422 and FAKE_KEY not in r.text
    assert db.get(AiKey, uuid.UUID(wid)) is None


@pytest.mark.parametrize("body", [{"provider": "ollama", "key": FAKE_KEY},
                                  {"provider": "openai", "key": "ngắn"},
                                  {"provider": "openai", "key": "sk-co dau cach o giua 0123456789"},
                                  {"provider": "gemini", "key": ""}])
def test_invalid_input_rejected_without_calling(shops, checker, body):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/ai-key", json=body)
    assert r.status_code == 422 and checker.calls == []


def test_custom_base_url_ignored(shops, checker, db):
    c, wid = shops.a
    r = c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "openai", "key": OPENAI_KEY,
                                                  "base_url": "http://169.254.169.254/"})
    assert r.status_code == 200
    conf = ai_keys.config_for_workspace(db, uuid.UUID(wid))
    assert "169.254" not in json.dumps(conf)


def test_check_endpoint_does_not_save(shops, checker, db):
    c, wid = shops.a
    r = c.post(f"/api/app/w/{wid}/ai-key/check", json={"provider": "gemini", "key": FAKE_KEY})
    assert r.status_code == 200 and r.json()["ok"] is True
    checker.reply = "quota"
    r = c.post(f"/api/app/w/{wid}/ai-key/check", json={"provider": "gemini", "key": FAKE_KEY})
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["error"]
    assert db.get(AiKey, uuid.UUID(wid)) is None


def test_delete_key(shops, checker, db):
    c, wid = shops.a
    c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    assert c.delete(f"/api/app/w/{wid}/ai-key").status_code == 204
    assert c.get(f"/api/app/w/{wid}/ai-key").json()["key"] is None
    assert db.get(AiKey, uuid.UUID(wid)) is None


def test_other_shop_cannot_touch(shops, checker):
    (ca, wa), (cb, _) = shops.a, shops.b
    ca.put(f"/api/app/w/{wa}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    assert cb.get(f"/api/app/w/{wa}/ai-key").status_code == 404
    assert cb.put(f"/api/app/w/{wa}/ai-key", json={"provider": "gemini", "key": OPENAI_KEY}).status_code == 404
    assert cb.delete(f"/api/app/w/{wa}/ai-key").status_code == 404


def test_only_owner_can_change_key(shops, checker, db, app_client):
    from app.xvai.saas import routes_ai_keys

    _, wid = shops.a
    m = app_client()
    m.app.include_router(routes_ai_keys.router)
    m.post("/api/app/auth/register", json={"email": "nhan-vien@vidu.vn", "password": "mat-khau-thu-123"})
    uid = db.scalar(select(User.id).where(User.email == "nhan-vien@vidu.vn"))
    db.add(Membership(user_id=uid, workspace_id=uuid.UUID(wid), role="member"))
    db.flush()
    assert m.get(f"/api/app/w/{wid}/ai-key").status_code == 200  # xem được 4 ký tự cuối
    assert m.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY}).status_code == 403
    assert m.delete(f"/api/app/w/{wid}/ai-key").status_code == 403


def test_secret_missing_on_server_gives_clear_error(shops, checker, monkeypatch):
    c, wid = shops.a
    monkeypatch.delenv("XVAI_KEYS_SECRET")
    r = c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    assert r.status_code == 503 and FAKE_KEY not in r.text


# --- job ------------------------------------------------------------------------------------------

def _make_job(c, wid):
    form = {"recipe_id": "ban_hang_tu_clip",
            "inputs": json.dumps({"product_name": "Áo thun", "highlights": "Mát\nRẻ"})}
    r = c.post(f"/api/app/w/{wid}/jobs", data=form, files=[("clips", ("a.mp4", b"x" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    return r.json()["job_id"]


def test_own_key_plan_marks_job_but_never_writes_key(shops, checker):
    c, wid = shops.a
    c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    jid = _make_job(c, wid)
    job_dir = shops.root / wid / jid
    assert JobContext.load(job_dir).data["ai_key"] == "shop"
    for f in job_dir.rglob("*"):
        if f.is_file():
            assert FAKE_KEY.encode() not in f.read_bytes(), f


def test_full_service_plan_does_not_mark_job(shops, db):
    c, wid = shops.a
    db.get(Workspace, uuid.UUID(wid)).plan_id = "tron_goi_khoi_dau"
    db.flush()
    jid = _make_job(c, wid)
    assert "ai_key" not in JobContext.load(shops.root / wid / jid).data


# --- trạm kịch bản dùng khóa của shop --------------------------------------------------------------

GOOD = {"hooks": ["Hook một nè", "Hook hai nè"], "body": ["Câu một.", "Câu hai.", "Câu ba."],
        "cta": "Chốt đơn ngay!", "caption": "Áo đẹp", "hashtags": ["#a", "#b", "#c"]}
PARAMS = {"product": "Áo thun cotton", "price": "199k", "highlights": "mát\nform rộng", "variants": 2}


@pytest.fixture
def shop_job(shops, checker, db, monkeypatch):
    """Job gói Tự có khóa đã lưu khóa; station đọc khóa qua `session_scope` trỏ vào phiên test."""
    import contextlib

    from app.xvai.saas import db as saas_db

    @contextlib.contextmanager
    def scope():
        yield db

    monkeypatch.setattr(saas_db, "session_scope", scope)
    c, wid = shops.a
    c.put(f"/api/app/w/{wid}/ai-key", json={"provider": "gemini", "key": FAKE_KEY})
    jid = _make_job(c, wid)
    return JobContext.load(shops.root / wid / jid), wid


@pytest.fixture
def llm_calls(monkeypatch):
    """Giả `_generate_response` của repo gốc, ghi lại cấu hình mỗi lần gọi."""
    from app.services import llm as llm_service
    from app.xvai.stations import script

    state = NS(calls=[], reply=json.dumps(GOOD, ensure_ascii=False))

    def fake(prompt, app_config=None, **kw):
        state.calls.append(app_config)
        if isinstance(state.reply, Exception):
            raise state.reply
        return state.reply

    monkeypatch.setattr(llm_service, "_generate_response", fake)
    monkeypatch.setattr(script, "llm_configured", lambda: True)  # Xưởng có khóa, nhưng job này không được dùng
    return state


def test_script_uses_shop_key_never_studio_key(shop_job, llm_calls):
    from app.xvai.stations.script import run_script

    ctx, _ = shop_job
    result = run_script(ctx, PARAMS)
    assert result.fallback is None and ctx.data["script"]["source"] == "llm"
    assert llm_calls.calls and all(conf and conf["gemini_api_key"] == FAKE_KEY for conf in llm_calls.calls)
    assert all(item["usd"] == 0 for item in ctx.data["cost"]["items"])  # khóa của khách: Xưởng không tốn


def test_shop_key_broken_falls_back_to_template_and_tells_shop(shop_job, llm_calls):
    from app.xvai.stations.script import run_script

    ctx, _ = shop_job
    llm_calls.reply = RuntimeError(f"401 Unauthorized key={FAKE_KEY}")
    sink: list[str] = []
    hid = logger.add(lambda m: sink.append(str(m)), level="DEBUG")
    try:
        result = run_script(ctx, PARAMS)
    finally:
        logger.remove(hid)
    assert ctx.data["script"]["source"] == "mau" and result.fallback == "mau_sau_loi_llm"
    assert any("Khóa AI của shop" in n for n in result.notes)
    assert all(conf is not None for conf in llm_calls.calls)  # không lần nào rơi về khóa của Xưởng
    ctx.save()
    for f in ctx.job_dir.rglob("*"):
        if f.is_file():
            assert FAKE_KEY.encode() not in f.read_bytes(), f
    assert FAKE_KEY not in "".join(sink)
    assert FAKE_KEY not in json.dumps(result.notes, ensure_ascii=False)


def test_shop_key_removed_falls_back_without_studio_key(shop_job, llm_calls, db):
    from app.xvai.stations.script import run_script

    ctx, wid = shop_job
    db.delete(db.get(AiKey, uuid.UUID(wid)))
    db.flush()
    result = run_script(ctx, PARAMS)
    assert ctx.data["script"]["source"] == "mau" and llm_calls.calls == []
    assert any("Khóa AI của shop" in n for n in result.notes)


def test_selling_plans_include_own_key():
    from app.xvai.saas import plans

    assert {p["id"] for p in plans.selling() if p["own_ai_key"]} == {"tu_khoa_khoi_dau", "tu_khoa_ban_chay"}
