"""T4.1: mua gói, hạn dùng, chặn tạo video khi hết hạn (Kế hoạch 4)."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.saas import plans
from app.xvai.saas.models import CreditLedger, Job, Payment, Workspace

KEY = "khoa-webhook-thu"
PLAN = "tron_goi_khoi_dau"


@pytest.fixture
def shop(shops, monkeypatch, db):
    """Shop A chưa có gói, ví 0."""
    from app.xvai.saas.models import Wallet

    monkeypatch.setenv("XVAI_SEPAY_API_KEY", KEY)
    ws = db.get(Workspace, uuid.UUID(shops.a.wid))
    ws.plan_id, ws.plan_expires_at = None, None
    db.get(Wallet, ws.id).balance = 0
    db.flush()
    shops.ws = ws
    return shops


def order(c, plan=PLAN):
    r = c.post(f"/api/app/w/{c.wid}/plan-orders", json={"plan_id": plan})
    assert r.status_code == 201, r.text
    return r.json()


def pay(client, code, amount=199000, tx=None):
    return client.post("/api/app/webhooks/sepay", headers={"Authorization": f"Apikey {KEY}"}, json={
        "id": tx or int(uuid.uuid4().int % 10**9), "transferType": "in", "transferAmount": amount, "content": code})


def make_video(c):
    return c.post(f"/api/app/w/{c.wid}/jobs", files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))],
                  data={"recipe_id": "ban_hang_tu_clip",
                        "inputs": json.dumps({"product_name": "Áo thun", "highlights": "mát", "variants": 1})})


def me_ws(c):
    return next(w for w in c.get("/api/app/auth/me").json()["workspaces"] if w["id"] == c.wid)


def test_plan_list_is_public_and_hides_unreleased(shop, monkeypatch):
    from app.xvai.saas import plans

    data = shop.new_client().get("/api/app/plans").json()
    # T4.5 xong thì mở bán gói Tự có khóa (Kế hoạch 4, đợt 3).
    assert [p["id"] for p in data["plans"]] == ["tron_goi_khoi_dau", "tron_goi_ban_chay",
                                                "tu_khoa_khoi_dau", "tu_khoa_ban_chay"]
    conf = plans.settings() | {"plans": [p | {"selling": p["id"] != "tu_khoa_ban_chay"}
                                         for p in plans.settings()["plans"]]}
    monkeypatch.setattr(plans, "settings", lambda: conf)
    hidden = shop.new_client().get("/api/app/plans").json()
    assert "tu_khoa_ban_chay" not in [p["id"] for p in hidden["plans"]]
    assert data["plans"][0] | {"id": None} == {"id": None, "name": "Trọn gói Khởi đầu", "amount_vnd": 199000,
                                               "credits": 240, "own_ai_key": False}
    assert data["plan_days"] == 30 and data["trial"] == {"days": 7, "credits": 15}


def test_cannot_order_unreleased_or_unknown_plan(shop, monkeypatch):
    from app.xvai.saas import plans

    conf = plans.settings() | {"plans": [p | {"selling": p["id"] != "tu_khoa_khoi_dau"}
                                         for p in plans.settings()["plans"]]}
    monkeypatch.setattr(plans, "settings", lambda: conf)
    for plan in ("tu_khoa_khoi_dau", "khong_co", "dung_thu"):
        r = shop.a.post(f"/api/app/w/{shop.a.wid}/plan-orders", json={"plan_id": plan})
        assert r.status_code == 422, plan


def test_paid_plan_opens_for_30_days_with_credits(shop, db):
    o = order(shop.a)
    assert o["kind"] == "plan" and o["amount_vnd"] == 199000 and "qr_payload" in o
    assert me_ws(shop.a)["plan_active"] is False
    assert pay(shop.new_client(), o["code"]).json()["result"] == "credited"
    ws = me_ws(shop.a)
    assert ws["plan_active"] is True and ws["plan_name"] == "Trọn gói Khởi đầu" and ws["balance"] == 240
    left = datetime.fromisoformat(ws["plan_expires_at"]) - datetime.now(UTC)
    assert timedelta(days=29, hours=23) < left <= timedelta(days=30)
    assert shop.ws.plan == "thang"  # video lưu 30 ngày
    assert "Trọn gói Khởi đầu" in db.scalar(select(CreditLedger.note).where(
        CreditLedger.workspace_id == shop.ws.id, CreditLedger.payment_id == uuid.UUID(o["id"])))


def test_webhook_replay_extends_once(shop, db):
    o = order(shop.a)
    pay(shop.new_client(), o["code"], tx=55)
    first = me_ws(shop.a)
    assert pay(shop.new_client(), o["code"], tx=55).json()["result"] == "duplicate"
    assert me_ws(shop.a) == first


def test_early_renewal_adds_days_and_keeps_credit(shop, db):
    shop.ws.plan_id, shop.ws.plan_expires_at = PLAN, datetime.now(UTC) + timedelta(days=10)
    db.flush()
    pay(shop.new_client(), order(shop.a)["code"])
    left = datetime.fromisoformat(me_ws(shop.a)["plan_expires_at"]) - datetime.now(UTC)
    assert timedelta(days=39, hours=23) < left <= timedelta(days=40)


def test_renewal_after_expiry_counts_from_payment(shop, db):
    shop.ws.plan_id, shop.ws.plan_expires_at = PLAN, datetime.now(UTC) - timedelta(days=100)
    db.flush()
    pay(shop.new_client(), order(shop.a)["code"])
    left = datetime.fromisoformat(me_ws(shop.a)["plan_expires_at"]) - datetime.now(UTC)
    assert timedelta(days=29, hours=23) < left <= timedelta(days=30)


def test_underpaid_plan_goes_to_review_and_stays_closed(shop, db):
    o = order(shop.a)
    assert pay(shop.new_client(), o["code"], amount=100000).json()["result"] == "review"
    assert me_ws(shop.a)["plan_active"] is False and me_ws(shop.a)["balance"] == 0


def test_expired_plan_blocks_new_video_but_keeps_credit_and_old_files(shop, db):
    pay(shop.new_client(), order(shop.a)["code"])
    job = make_video(shop.a).json()["job_id"]
    out = shop.jobs_root / shop.a.wid / job / "output"
    out.mkdir(parents=True, exist_ok=True)
    (out / "v1.mp4").write_bytes(b"video")
    shop.ws.plan_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()
    r = make_video(shop.a)
    assert r.status_code == 402 and "gia hạn" in r.json()["detail"]
    assert len(db.scalars(select(Job.id).where(Job.workspace_id == shop.ws.id)).all()) == 1
    assert me_ws(shop.a)["balance"] == 235
    assert shop.a.get(f"/api/app/w/{shop.a.wid}/jobs/{job}/files/v1.mp4").status_code == 200
    # job lỗi đã giữ credit từ trước thì vẫn chạy tiếp được
    db.get(Job, uuid.UUID(job)).status = "failed"
    db.flush()
    assert shop.a.post(f"/api/app/w/{shop.a.wid}/jobs/{job}/resume").status_code == 200
    # gia hạn: dùng lại ngay, credit cũ còn nguyên
    pay(shop.new_client(), order(shop.a)["code"])
    assert me_ws(shop.a)["balance"] == 475
    assert make_video(shop.a).status_code == 200


def test_never_bought_plan_gets_clear_message(shop):
    r = make_video(shop.a)
    assert r.status_code == 402 and "Chọn gói" in r.json()["detail"]
    assert shop.started == []


def test_topup_needs_active_plan(shop, db):
    """Nạp lẻ khi chưa có gói thì credit không dùng được: chặn trước khi khách chuyển tiền."""
    url = f"/api/app/w/{shop.a.wid}/topups"
    r = shop.a.post(url, json={"package_id": "goi_50k"})
    assert r.status_code == 409 and "gói" in r.json()["detail"]
    pay(shop.new_client(), order(shop.a)["code"])
    assert shop.a.post(url, json={"package_id": "goi_50k"}).status_code == 201


def test_b_cannot_order_for_a(shop):
    assert shop.b.post(f"/api/app/w/{shop.a.wid}/plan-orders", json={"plan_id": PLAN}).status_code == 404


def test_admin_resolves_underpaid_plan_payment(shop, db):
    o = order(shop.a)
    pay(shop.new_client(), o["code"], amount=198000)
    admin = shop.make_admin()
    row = admin.get("/api/app/admin/overview").json()["review_payments"][0]
    assert row["plan_id"] == PLAN and row["workspace_id"] == shop.a.wid
    r = admin.post(f"/api/app/admin/payments/{o['id']}/resolve",
                   json={"workspace_id": shop.a.wid, "plan_id": PLAN})
    assert r.status_code == 200 and r.json()["balance"] == 240
    assert me_ws(shop.a)["plan_active"] is True


def test_admin_resolves_transfer_without_code_as_plan(shop, db):
    pay(shop.new_client(), "quen ghi ma", tx=901)
    admin = shop.make_admin()
    pid = db.scalar(select(Payment.id).where(Payment.provider_tx_id == "901"))
    url = f"/api/app/admin/payments/{pid}/resolve"
    assert admin.post(url, json={"workspace_id": shop.a.wid, "plan_id": "khong_co"}).status_code == 422
    assert admin.post(url, json={"workspace_id": shop.a.wid}).status_code == 422
    assert admin.post(url, json={"workspace_id": shop.a.wid, "plan_id": PLAN}).status_code == 200
    assert me_ws(shop.a)["plan_active"] is True and me_ws(shop.a)["balance"] == 240


def test_plan_config_is_consistent():
    conf = plans.settings()
    ids = [p["id"] for p in conf["plans"]]
    assert len(ids) == len(set(ids)) and conf["trial"]["id"] not in ids
    assert all(p["amount_vnd"] > 0 and p["credits"] > 0 for p in conf["plans"])
