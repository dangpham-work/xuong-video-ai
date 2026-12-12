"""T4.2: xác thực email, dùng thử miễn phí, đặt lại mật khẩu (Kế hoạch 4)."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.saas import mailer
from app.xvai.saas.models import EmailToken, User

PW, NEW_PW = "matkhau-dai-du", "mat-khau-moi-456"


@pytest.fixture
def mail(app_client, monkeypatch):
    """Client và hộp thư giả: danh sách (địa chỉ nhận, tiêu đề, nội dung)."""
    monkeypatch.setenv("XVAI_PUBLIC_URL", "https://xuong.vidu.vn/")
    box = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: box.append((to, subject, body)))
    app_client.box = box
    return app_client


def register(c, email="shop@vidu.vn"):
    r = c.post("/api/app/auth/register", json={"email": email, "password": PW})
    assert r.status_code == 201, r.text
    return r.json()


def token(box, i=-1):
    return re.search(r"#ma=([\w-]+)", box[i][2]).group(1)


def verify(c, tok):
    return c.post("/api/app/auth/verify", json={"token": tok})


def ws(c):
    return c.get("/api/app/auth/me").json()["workspaces"][0]


def test_register_sends_link_and_gives_nothing_yet(mail):
    c = mail()
    me = register(c)
    assert me["email_verified"] is False and me["workspaces"][0]["plan_active"] is False
    to, subject, body = mail.box[0]
    assert to == "shop@vidu.vn" and "Xác nhận email" in subject
    assert "https://xuong.vidu.vn/xac-nhan-email#ma=" in body


def test_verify_opens_trial_once(mail, db):
    c = mail()
    register(c)
    tok = token(mail.box)
    r = verify(mail(), tok)  # mở link ở máy khác, chưa đăng nhập
    assert r.status_code == 200 and r.json() == {"trial": True}
    me = c.get("/api/app/auth/me").json()
    w = me["workspaces"][0]
    assert me["email_verified"] is True
    assert w["plan_active"] is True and w["plan_name"] == "Dùng thử" and w["balance"] == 15
    left = datetime.fromisoformat(w["plan_expires_at"]) - datetime.now(UTC)
    assert timedelta(days=6, hours=23) < left <= timedelta(days=7)
    assert verify(mail(), tok).status_code == 400
    assert ws(c)["balance"] == 15


def test_same_mailbox_gets_one_trial(mail):
    for i, email in enumerate(["lan.shop@gmail.com", "lanshop+2@gmail.com", "LanShop@googlemail.com"]):
        c = mail()
        register(c, email)
        assert verify(c, token(mail.box)).json() == {"trial": i == 0}, email
        assert ws(c)["balance"] == (15 if i == 0 else 0)


def test_dots_matter_outside_gmail(mail):
    for email in ("a.b@vidu.vn", "ab@vidu.vn"):
        c = mail()
        register(c, email)
        assert verify(c, token(mail.box)).json() == {"trial": True}


def test_second_shop_has_no_trial(mail, db):
    from app.xvai.saas import deps, routes_jobs

    c = mail()
    register(c)
    verify(c, token(mail.box))
    c.app.include_router(routes_jobs.router)
    c.app.dependency_overrides[deps.get_db] = lambda: db
    assert c.post("/api/app/workspaces", json={"name": "Shop hai"}).status_code == 201
    # Chọn theo tên: trong test mọi thứ chung một transaction nên hai shop trùng created_at, thứ tự không chắc.
    second = next(w for w in c.get("/api/app/auth/me").json()["workspaces"] if w["name"] == "Shop hai")
    assert second["plan_active"] is False and second["balance"] == 0


def test_verify_rejects_wrong_expired_and_wrong_purpose(mail, db):
    c = mail()
    register(c)
    assert verify(c, "ma-bay-ba").status_code == 400
    c.post("/api/app/auth/forgot", json={"email": "shop@vidu.vn"})
    assert verify(c, token(mail.box)).status_code == 400  # mã đặt lại mật khẩu không dùng để xác nhận
    db.query(EmailToken).update({EmailToken.expires_at: datetime.now(UTC) - timedelta(seconds=1)})
    db.flush()
    assert verify(c, token(mail.box, 0)).status_code == 400


def test_token_stored_hashed(mail, db):
    register(mail())
    assert token(mail.box) not in db.scalars(select(EmailToken.id)).all()


def test_resend_limited_to_3_per_hour(mail):
    c = mail()
    assert c.post("/api/app/auth/verify/resend").status_code == 401
    register(c)  # thư thứ nhất
    assert c.post("/api/app/auth/verify/resend").status_code == 202
    assert c.post("/api/app/auth/verify/resend").status_code == 202
    assert c.post("/api/app/auth/verify/resend").status_code == 429
    assert len(mail.box) == 3
    verify(c, token(mail.box))
    assert c.post("/api/app/auth/verify/resend").status_code == 409


def test_forgot_same_answer_for_unknown_email(mail):
    register(mail())
    known = mail().post("/api/app/auth/forgot", json={"email": "Shop@vidu.vn"})
    unknown = mail().post("/api/app/auth/forgot", json={"email": "khongco@vidu.vn"})
    assert known.status_code == unknown.status_code == 202 and known.json() == unknown.json()
    assert len(mail.box) == 2 and "/dat-lai-mat-khau#ma=" in mail.box[1][2]


def test_forgot_limited_silently_and_skips_locked(mail, db):
    register(mail())
    for _ in range(5):
        assert mail().post("/api/app/auth/forgot", json={"email": "shop@vidu.vn"}).status_code == 202
    assert len(mail.box) == 1 + 3
    db.query(EmailToken).delete()
    db.query(User).update({User.locked_at: datetime.now(UTC)})
    db.flush()
    assert mail().post("/api/app/auth/forgot", json={"email": "shop@vidu.vn"}).status_code == 202
    assert len(mail.box) == 4


def test_reset_changes_password_and_signs_out_everywhere(mail):
    c = mail()
    register(c)
    for _ in range(5):  # quên mật khẩu nên đã gõ sai tới mức bị tạm khóa
        mail().post("/api/app/auth/login", json={"email": "shop@vidu.vn", "password": "sai"})
    mail().post("/api/app/auth/forgot", json={"email": "shop@vidu.vn"})
    mail().post("/api/app/auth/forgot", json={"email": "shop@vidu.vn"})
    older, tok = token(mail.box, -2), token(mail.box)
    reset = lambda t, p: mail().post("/api/app/auth/reset", json={"token": t, "password": p})  # noqa: E731
    assert reset(tok, "ngan").status_code == 422
    assert reset(tok, NEW_PW).status_code == 204
    assert c.get("/api/app/auth/me").status_code == 401
    assert reset(tok, NEW_PW).status_code == 400 and reset(older, NEW_PW).status_code == 400
    login = lambda p: mail().post("/api/app/auth/login", json={"email": "shop@vidu.vn", "password": p})  # noqa: E731
    assert login(NEW_PW).status_code == 200 and login(PW).status_code == 401


def test_mail_failure_does_not_break_register_or_leak(mail, monkeypatch):
    from loguru import logger

    def boom(*a):
        raise OSError("smtp từ chối shop@vidu.vn")

    monkeypatch.setattr(mailer, "send", boom)
    lines = []
    sink = logger.add(lines.append)
    register(mail())
    logger.remove(sink)
    assert any("không gửi được thư" in x for x in lines) and not any("shop@vidu.vn" in x for x in lines)


def test_send_requires_config(monkeypatch):
    for k in ("XVAI_SMTP_HOST", "XVAI_MAIL_DIR"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(mailer.MailNotConfigured):
        mailer.send("a@vidu.vn", "Chào", "Nội dung")


def test_send_uses_tls_and_login(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def starttls(self, context):
            calls.append(("tls", context.check_hostname))

        def login(self, user, password):
            calls.append(("login", user))

        def send_message(self, msg):
            calls.append(("send", msg["To"], msg["From"], msg["Subject"], msg.get_content().strip()))

    for k, v in {"XVAI_SMTP_HOST": "smtp.vidu.vn", "XVAI_SMTP_USER": "u", "XVAI_SMTP_PASSWORD": "p",
                 "XVAI_MAIL_FROM": "Xưởng <no-reply@vidu.vn>"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("XVAI_SMTP_PORT", raising=False)
    monkeypatch.delenv("XVAI_MAIL_DIR", raising=False)
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    mailer.send("a@vidu.vn", "Chào bạn", "Nội dung")
    assert calls[:3] == [("connect", "smtp.vidu.vn", 587), ("tls", True), ("login", "u")]
    assert calls[3][1] == "a@vidu.vn" and calls[3][3:] == ("Chào bạn", "Nội dung")
