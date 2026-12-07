"""T2.2: đăng ký, đăng nhập, phiên (Kế hoạch 2, mục 3.3)."""

import hashlib
from datetime import UTC, datetime

from sqlalchemy import select

from app.xvai.saas.models import Membership, User, UserSession, Wallet

PW = "matkhau-dai-du"


def _register(c, email="shop@vidu.vn", password=PW, **extra):
    return c.post("/api/app/auth/register", json={"email": email, "password": password, **extra})


def test_register_creates_workspace_and_zero_wallet(app_client, db):
    c = app_client()
    r = _register(c)
    assert r.status_code == 201, r.text
    me = c.get("/api/app/auth/me").json()
    assert me["email"] == "shop@vidu.vn"
    assert len(me["workspaces"]) == 1 and me["workspaces"][0]["role"] == "owner"
    wid = me["workspaces"][0]["id"]
    assert db.scalar(select(Wallet.balance).where(Wallet.workspace_id == wid)) == 0


def test_register_rejects_duplicate_email_case_insensitive(app_client):
    c = app_client()
    assert _register(c, "A@Vidu.vn").status_code == 201
    r = _register(app_client(), "a@vidu.vn")
    assert r.status_code == 409
    assert "đã được dùng" in r.json()["detail"]


def test_register_normalizes_email(app_client, db):
    _register(app_client(), "  Shop@Vidu.VN ")
    assert db.scalar(select(User.email)) == "shop@vidu.vn"


def test_register_rejects_bad_email(app_client):
    assert _register(app_client(), "khong-phai-email").status_code == 422


def test_password_min_length_10(app_client):
    r = _register(app_client(), password="ngan12345")
    assert r.status_code == 422
    assert "10 ký tự" in r.json()["detail"]


def test_password_stored_as_argon2(app_client, db):
    _register(app_client())
    assert db.scalar(select(User.password_hash)).startswith("$argon2id$")


def test_session_token_stored_hashed(app_client, db):
    c = app_client()
    _register(c)
    token = c.cookies.get("xv_session")
    assert token
    stored = db.scalars(select(UserSession.id)).all()
    assert token not in stored
    assert hashlib.sha256(token.encode()).hexdigest() in stored


def test_cookie_flags(app_client, monkeypatch):
    monkeypatch.delenv("XVAI_DEV")
    r = _register(app_client())
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" in cookie


def test_me_requires_login(app_client):
    assert app_client().get("/api/app/auth/me").status_code == 401


def test_login_then_me(app_client):
    _register(app_client())
    c = app_client()
    r = c.post("/api/app/auth/login", json={"email": "SHOP@vidu.vn", "password": PW})
    assert r.status_code == 200
    assert c.get("/api/app/auth/me").status_code == 200


def test_login_wrong_password_vietnamese_message(app_client):
    _register(app_client())
    r = app_client().post("/api/app/auth/login", json={"email": "shop@vidu.vn", "password": "sai-mat-khau"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Email hoặc mật khẩu không đúng"


def test_login_unknown_email_same_message(app_client):
    r = app_client().post("/api/app/auth/login", json={"email": "khongco@vidu.vn", "password": PW})
    assert r.status_code == 401
    assert r.json()["detail"] == "Email hoặc mật khẩu không đúng"


def test_logout_revokes_session(app_client, db):
    c = app_client()
    _register(c)
    token = c.cookies.get("xv_session")
    assert c.post("/api/app/auth/logout").status_code == 204
    c2 = app_client()
    c2.cookies.set("xv_session", token)
    assert c2.get("/api/app/auth/me").status_code == 401
    assert db.scalar(select(UserSession.revoked_at)) is not None


def test_expired_session_rejected(app_client, db):
    c = app_client()
    _register(c)
    db.query(UserSession).update({UserSession.expires_at: datetime(2020, 1, 1, tzinfo=UTC)})
    db.flush()
    assert c.get("/api/app/auth/me").status_code == 401


def test_login_rate_limited_after_5_failures(app_client):
    _register(app_client())
    c = app_client()
    for _ in range(5):
        assert c.post("/api/app/auth/login", json={"email": "shop@vidu.vn", "password": "sai"}).status_code == 401
    r = c.post("/api/app/auth/login", json={"email": "shop@vidu.vn", "password": PW})
    assert r.status_code == 429
    assert "15 phút" in r.json()["detail"]


def test_locked_user_cannot_use_session(app_client, db):
    c = app_client()
    _register(c)
    db.query(User).update({User.locked_at: datetime.now(UTC)})
    db.flush()
    assert c.get("/api/app/auth/me").status_code == 423


def test_register_owner_membership(app_client, db):
    _register(app_client())
    assert db.scalar(select(Membership.role)) == "owner"
