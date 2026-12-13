"""T5.4: webhook gửi đi: chặn SSRF, ký HMAC, gửi lại theo lịch, gửi thử và gửi lại bằng tay (Kế hoạch 5)."""

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.saas import api_keys, jobs_sync, webhooks
from app.xvai.saas.models import Job, WebhookDelivery, Workspace
from test.xvai.saas.test_open_api import err, post_job

ROOT = "goc-bi-mat-cho-test-webhook-du-32-ky-tu"
PUBLIC = {"shop.vidu.vn": ["93.184.216.34"], "noi-bo.vidu.vn": ["10.0.0.5"], "lan.vidu.vn": ["93.184.216.34", "::1"]}


@pytest.fixture
def hook(api, monkeypatch):
    """API đối tác + DNS giả + bên nhận giả (ghi lại mọi lần gửi, trả mã trong `hook.codes`)."""
    monkeypatch.setenv("XVAI_WEBHOOK_SECRET", ROOT)
    monkeypatch.setenv("XVAI_PUBLIC_URL", "https://app.vidu.vn")
    monkeypatch.setattr(webhooks, "resolve", lambda host: PUBLIC.get(host, []))
    sent: list[dict] = []
    codes: list[int] = []

    def fake_post(url, ip, body, headers):
        sent.append({"url": url, "ip": ip, "body": body, "headers": headers})
        return codes.pop(0) if codes else 200

    monkeypatch.setattr(webhooks, "_post", fake_post)
    api.sent, api.codes = sent, codes
    return api


# ---- chặn SSRF ----

@pytest.mark.parametrize("url", [
    "http://shop.vidu.vn/hook",            # không phải https
    "https://127.0.0.1/hook",
    "https://169.254.169.254/latest/meta-data",
    "https://10.1.2.3/hook",
    "https://[::1]/hook",
    "https://noi-bo.vidu.vn/hook",         # tên miền phân giải ra IP nội bộ
    "https://lan.vidu.vn/hook",            # một trong các IP là nội bộ
    "https://khong-ton-tai.vidu.vn/hook",  # không phân giải được
    "https://user:pass@shop.vidu.vn/hook",
    "ftp://shop.vidu.vn/x",
])
def test_unsafe_urls_are_rejected(hook, url):
    with pytest.raises(webhooks.UnsafeUrl):
        webhooks.check_url(url)


def test_public_https_url_is_accepted(hook):
    assert webhooks.check_url("https://shop.vidu.vn:8443/hook?x=1") == ["93.184.216.34"]


def test_create_job_checks_webhook_url(hook, db):
    r = post_job(hook.key_a, webhook_url="https://169.254.169.254/x")
    assert r.status_code == 422 and err(r) == "invalid_input" and "webhook_url" in r.json()["error"]["fields"]
    r = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook")
    assert r.status_code == 202
    assert db.get(Job, uuid.UUID(r.json()["job_id"])).webhook_url == "https://shop.vidu.vn/hook"


# ---- xếp hàng khi job kết thúc ----

def finish(hook, db, job_id, status="done"):
    job_dir = hook.jobs_root / hook.key_a.wid / job_id
    ctx = JobContext.load(job_dir)
    ctx.data["export"] = {"files": ["v1.mp4"]}
    for name in ctx.stations or {"render": None}:
        ctx.stations[name] = StationState(status="done" if status == "done" else "failed")
    ctx.save()
    if status == "done":
        from app.xvai.saas import credit
        credit.settle_job(db, uuid.UUID(job_id), "done", 15)
    else:
        db.get(Job, uuid.UUID(job_id)).status = "failed"
    webhooks.enqueue_for(db, db.get(Job, uuid.UUID(job_id)), ctx)
    db.flush()


def deliveries(db):
    return db.scalars(select(WebhookDelivery).order_by(WebhookDelivery.created_at)).all()


def test_finished_job_queues_one_delivery(hook, db):
    job_id = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook").json()["job_id"]
    finish(hook, db, job_id)
    finish(hook, db, job_id)  # đồng bộ lại không gửi hai lần
    [d] = deliveries(db)
    assert (d.event, d.status, d.url, d.attempts) == ("job.succeeded", "pending", "https://shop.vidu.vn/hook", 0)
    assert d.payload["status"] == "succeeded" and d.payload["job_id"] == job_id
    assert d.payload["files"] == [{"name": "v1.mp4", "url": f"https://app.vidu.vn/api/open/v1/jobs/{job_id}/files/v1.mp4"}]


def test_job_without_webhook_url_queues_nothing(hook, db):
    job_id = post_job(hook.key_a).json()["job_id"]
    finish(hook, db, job_id, "failed")
    assert deliveries(db) == []


def test_sync_job_queues_on_transition(hook, db):
    """jobs_sync (đường thật của worker) xếp lần gửi khi job lỗi."""
    job_id = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook").json()["job_id"]
    job_dir = hook.jobs_root / hook.key_a.wid / job_id
    ctx = JobContext.load(job_dir)
    ctx.stations["ingest"] = StationState(status="failed", error="hỏng")
    ctx.save()
    jobs_sync.sync_job(db, job_dir)
    [d] = deliveries(db)
    assert d.event == "job.failed" and d.payload["status"] == "failed"


# ---- gửi ----

def test_delivery_is_signed(hook, db):
    job_id = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook").json()["job_id"]
    finish(hook, db, job_id)
    assert webhooks.deliver_due(db) == 1
    [call] = hook.sent
    assert call["ip"] == "93.184.216.34" and call["url"] == "https://shop.vidu.vn/hook"
    t, v1 = (kv.split("=", 1)[1] for kv in call["headers"]["X-Xvai-Signature"].split(","))
    secret = api_keys.webhook_secret(db.get(Workspace, uuid.UUID(hook.key_a.wid)))
    good = hmac.new(secret.encode(), f"{t}.".encode() + call["body"], hashlib.sha256).hexdigest()
    assert hmac.compare_digest(v1, good)
    tampered = hmac.new(secret.encode(), f"{t}.".encode() + call["body"][:-1] + b" ", hashlib.sha256).hexdigest()
    assert tampered != v1
    assert json.loads(call["body"])["event"] == "job.succeeded"
    [d] = deliveries(db)
    assert (d.status, d.attempts, d.response_code) == ("succeeded", 1, 200)


def test_retries_on_schedule_then_fails(hook, db):
    job_id = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook").json()["job_id"]
    finish(hook, db, job_id)
    hook.codes.extend([500, 500, 500, 500])
    now = datetime.now(UTC)
    for minutes in (1, 5, 30):
        assert webhooks.deliver_due(db, now=now) == 1
        [d] = deliveries(db)
        assert d.status == "pending" and d.response_code == 500
        assert d.next_attempt_at == pytest.approx(now + timedelta(minutes=minutes), abs=timedelta(seconds=1))
        assert webhooks.deliver_due(db, now=now) == 0  # chưa tới giờ
        now = d.next_attempt_at
    assert webhooks.deliver_due(db, now=now) == 1
    [d] = deliveries(db)
    assert (d.status, d.attempts, d.next_attempt_at) == ("failed", 4, None)
    assert len(hook.sent) == 4


def test_ip_is_checked_again_at_send_time(hook, db, monkeypatch):
    job_id = post_job(hook.key_a, webhook_url="https://shop.vidu.vn/hook").json()["job_id"]
    finish(hook, db, job_id)
    monkeypatch.setitem(PUBLIC, "shop.vidu.vn", ["127.0.0.1"])  # DNS đổi sau khi tạo job
    webhooks.deliver_due(db)
    [d] = deliveries(db)
    assert hook.sent == [] and d.response_code is None and d.attempts == 1


def test_real_post_refuses_redirect_and_times_out_fast():
    assert webhooks.TIMEOUT_SECONDS == 10 and webhooks.FOLLOW_REDIRECTS is False


# ---- trang Webhook: gửi thử, gửi lại ----

def hook_url(c, tail=""):
    return f"/api/app/w/{c.wid}/webhook{tail}"


def test_send_test_event(hook, db):
    r = hook.a.post(hook_url(hook.a, "/test"), json={"url": "https://shop.vidu.vn/hook"})
    assert r.status_code == 200, r.text
    assert r.json()["delivery"]["status"] == "succeeded" and r.json()["delivery"]["event"] == "ping"
    assert json.loads(hook.sent[0]["body"])["event"] == "ping"
    r = hook.a.post(hook_url(hook.a, "/test"), json={"url": "https://10.0.0.1/x"})
    assert r.status_code == 422
    shown = hook.a.get(hook_url(hook.a)).json()["deliveries"]
    assert [d["event"] for d in shown] == ["ping"]


def test_resend_creates_a_new_attempt(hook, db):
    hook.codes.append(500)
    r = hook.a.post(hook_url(hook.a, "/test"), json={"url": "https://shop.vidu.vn/hook"})
    first = r.json()["delivery"]
    assert first["status"] == "failed" and first["response_code"] == 500  # gửi thử không tự gửi lại
    r = hook.a.post(hook_url(hook.a, f"/deliveries/{first['id']}/resend"))
    assert r.status_code == 200 and r.json()["delivery"]["status"] == "succeeded"
    assert len(deliveries(db)) == 2 and len(hook.sent) == 2
    other = hook.b.post(hook_url(hook.b, f"/deliveries/{first['id']}/resend"))
    assert other.status_code == 404


def test_member_cannot_send(hook, db):
    from app.xvai.saas.models import Membership

    db.execute(Membership.__table__.update().where(Membership.workspace_id == uuid.UUID(hook.a.wid))
               .values(role="member"))
    db.flush()
    assert hook.a.post(hook_url(hook.a, "/test"), json={"url": "https://shop.vidu.vn/hook"}).status_code == 403


@pytest.fixture
def tls_server(tmp_path, monkeypatch):
    """Máy chủ HTTPS thật trên 127.0.0.1, chứng chỉ tự ký cho tên `bennhan.test`."""
    import http.server
    import shutil
    import ssl
    import subprocess
    import threading

    if not shutil.which("openssl"):
        pytest.skip("không có openssl")
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=bennhan.test",
                    "-addext", "subjectAltName=DNS:bennhan.test", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    got: list[dict] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            got.append({"path": self.path, "host": self.headers["Host"], "sig": self.headers["X-Xvai-Signature"],
                        "body": self.rfile.read(int(self.headers["Content-Length"]))})
            if self.path == "/chuyen":
                self.send_response(302)
                self.send_header("Location", "https://bennhan.test/khac")
            else:
                self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import certifi
    monkeypatch.setattr(certifi, "where", lambda: str(cert))
    yield srv.server_address[1], got
    srv.shutdown()


def test_real_post_pins_ip_keeps_hostname_and_does_not_follow_redirect(tls_server):
    port, got = tls_server
    url = f"https://bennhan.test:{port}/hook?x=1"
    code = webhooks._post(url, "127.0.0.1", b'{"a":1}', {"X-Xvai-Signature": "t=1,v1=ab"})
    assert code == 204
    assert got[0] == {"path": "/hook?x=1", "host": f"bennhan.test:{port}", "sig": "t=1,v1=ab", "body": b'{"a":1}'}
    assert webhooks._post(f"https://bennhan.test:{port}/chuyen", "127.0.0.1", b"{}", {}) == 302
    assert len(got) == 2  # không đi theo Location


def test_real_post_checks_certificate_name(tls_server):
    port, _ = tls_server
    with pytest.raises(Exception):  # chứng chỉ cấp cho bennhan.test, không phải ten-khac.test
        webhooks._post(f"https://ten-khac.test:{port}/hook", "127.0.0.1", b"{}", {})
