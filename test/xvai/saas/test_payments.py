"""T2.5: lệnh nạp và webhook Sepay (Kế hoạch 2, mục 5 dòng 2 và 3)."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.saas.models import Payment, Wallet

KEY = "khoa-webhook-thu"


@pytest.fixture
def pay(shops, monkeypatch, db):
    from app.xvai.saas import routes_payments

    for k, v in {"XVAI_SEPAY_API_KEY": KEY, "XVAI_BANK_BIN": "970436", "XVAI_BANK_ACCOUNT": "0011001234567",
                 "XVAI_BANK_ACCOUNT_NAME": "XUONG VIDEO AI"}.items():
        monkeypatch.setenv(k, v)
    shops.app.include_router(routes_payments.router)
    for c in (shops.a, shops.b):
        db.get(Wallet, uuid.UUID(c.wid)).balance = 0
    db.flush()
    return shops


def topup(c, package="goi_50k"):
    r = c.post(f"/api/app/w/{c.wid}/topups", json={"package_id": package})
    assert r.status_code == 201, r.text
    return r.json()


def hook(client, content, amount=50000, tx=None, key=KEY, transfer_type="in"):
    body = {"id": tx or int(uuid.uuid4().int % 10**9), "gateway": "Vietcombank",
            "transactionDate": "2026-12-08 10:00:00", "accountNumber": "0011001234567", "subAccount": "",
            "code": None, "content": content, "transferType": transfer_type, "description": content,
            "transferAmount": amount, "accumulated": 0, "referenceCode": "FT1"}
    return client.post("/api/app/webhooks/sepay", json=body, headers={"Authorization": f"Apikey {key}"})


def bal(c):
    return c.get(f"/api/app/w/{c.wid}/wallet").json()["balance"]


def test_topup_code_unique_and_in_qr(pay):
    t1, t2 = topup(pay.a), topup(pay.a)
    assert t1["code"] != t2["code"] and t1["code"].startswith("XV") and len(t1["code"]) == 8
    assert "0808" + t1["code"] in t1["qr_payload"]
    assert t1["amount_vnd"] == 50000 and t1["credits"] == 50
    assert t1["bank"]["account"] == "0011001234567"


def test_unknown_package_422(pay):
    assert pay.a.post(f"/api/app/w/{pay.a.wid}/topups", json={"package_id": "goi_mien_phi"}).status_code == 422


def test_webhook_rejects_wrong_key(pay, db):
    t = topup(pay.a)
    assert hook(pay.new_client(), t["code"], key="sai").status_code == 401
    assert bal(pay.a) == 0


def test_webhook_credits_exact_amount(pay, db):
    t = topup(pay.a, "goi_200k")
    r = hook(pay.new_client(), f"{t['code']} nap tien", amount=200000)
    assert r.status_code == 200 and r.json() == {"success": True, "result": "credited"}
    assert bal(pay.a) == 220
    assert pay.a.get(f"/api/app/w/{pay.a.wid}/topups/{t['id']}").json()["status"] == "paid"


def test_webhook_replay_credits_once(pay):
    t = topup(pay.a)
    assert hook(pay.new_client(), t["code"], tx=777).json()["result"] == "credited"
    r = hook(pay.new_client(), t["code"], tx=777)
    assert r.status_code == 200 and r.json()["result"] == "duplicate"
    assert bal(pay.a) == 50


def test_second_transfer_same_code_goes_to_review(pay):
    t = topup(pay.a)
    hook(pay.new_client(), t["code"], tx=1)
    assert hook(pay.new_client(), t["code"], tx=2).json()["result"] == "review"
    assert bal(pay.a) == 50


def test_webhook_unknown_code_goes_to_review(pay, db):
    r = hook(pay.new_client(), "chuyen tien khong ghi ma")
    assert r.json()["result"] == "review"
    row = db.scalars(select(Payment).where(Payment.status == "review")).one()
    assert row.workspace_id is None and row.amount_vnd == 50000


def test_webhook_underpaid_not_credited(pay):
    t = topup(pay.a)
    assert hook(pay.new_client(), t["code"], amount=49000).json()["result"] == "review"
    assert bal(pay.a) == 0


def test_webhook_outgoing_transfer_ignored(pay):
    t = topup(pay.a)
    assert hook(pay.new_client(), t["code"], transfer_type="out").json()["result"] == "ignored"
    assert bal(pay.a) == 0


def test_webhook_code_case_and_spacing(pay):
    t = topup(pay.a)
    spaced = f"MBVCB.123 xv {t['code'][2:].lower()} chuyen khoan"
    assert hook(pay.new_client(), spaced).json()["result"] == "credited"
    assert bal(pay.a) == 50


def test_expired_topup_goes_to_review(pay, db):
    t = topup(pay.a)
    db.get(Payment, uuid.UUID(t["id"])).created_at = datetime.now(UTC) - timedelta(hours=25)
    db.flush()
    assert hook(pay.new_client(), t["code"]).json()["result"] == "review"
    assert bal(pay.a) == 0


def test_webhook_without_server_key_503(pay, monkeypatch):
    monkeypatch.delenv("XVAI_SEPAY_API_KEY")
    assert hook(pay.new_client(), "XVAAAAAA").status_code == 503


def test_b_cannot_see_a_topup(pay):
    t = topup(pay.a)
    assert pay.b.get(f"/api/app/w/{pay.a.wid}/topups/{t['id']}").status_code == 404
    assert pay.b.get(f"/api/app/w/{pay.b.wid}/topups/{t['id']}").status_code == 404


def test_packages_listed(pay):
    ids = [p["id"] for p in pay.a.get("/api/app/topup-packages").json()["packages"]]
    assert ids == ["goi_50k", "goi_200k", "goi_500k"]
