"""T6.10: biểu đồ credit đã dùng, xuất CSV lịch sử, phiếu thu (Figma khung 13). Không phải hóa đơn VAT."""

import csv
import io
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.saas import credit
from app.xvai.saas.models import CreditLedger, Job, Membership, Payment


@pytest.fixture
def client(shops):
    from app.xvai.saas import routes_wallet

    shops.app.include_router(routes_wallet.router)
    return shops


def job(db, wid, hold, when=None):
    owner = db.scalar(select(Membership.user_id).where(Membership.workspace_id == uuid.UUID(wid)))
    j = Job(workspace_id=uuid.UUID(wid), user_id=owner, recipe_id="ban_hang_tu_clip", status="queued")
    db.add(j)
    db.flush()
    credit.hold(db, j.workspace_id, j.id, hold)
    if when:
        for r in db.query(CreditLedger).filter(CreditLedger.job_id == j.id):
            r.created_at = when
    db.flush()
    return j


def test_usage_by_day(client, db):
    wid = client.a.wid
    now = datetime.now(UTC)
    job(db, wid, 10)
    job(db, wid, 5)
    job(db, wid, 7, when=now - timedelta(days=3))
    job(db, wid, 9, when=now - timedelta(days=30))  # ngoài 14 ngày
    r = client.a.get(f"/api/app/w/{wid}/wallet/usage?days=14")
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["days"]) == 14
    assert body["days"][-1]["used"] == 15
    assert body["days"][-4]["used"] == 7
    assert body["total"] == 22


def test_usage_counts_refund(client, db):
    wid = client.a.wid
    j = job(db, wid, 10)
    credit.settle_job(db, j.id, "system_error", 0)  # lỗi hệ thống: hoàn đủ
    db.flush()
    body = client.a.get(f"/api/app/w/{wid}/wallet/usage").json()
    assert body["days"][-1]["used"] == 0


def test_usage_days_bounds(client):
    assert client.a.get(f"/api/app/w/{client.a.wid}/wallet/usage?days=0").status_code == 422
    assert client.a.get(f"/api/app/w/{client.a.wid}/wallet/usage?days=400").status_code == 422


def test_export_csv(client, db):
    wid = client.a.wid
    job(db, wid, 10)
    r = client.a.get(f"/api/app/w/{wid}/wallet/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.text.lstrip("﻿"))))
    assert rows[0] == ["Thời gian", "Loại", "Credit", "Mã video", "Ghi chú"]
    kinds = [row[1] for row in rows[1:]]
    assert "Giữ credit cho video" in kinds and "Nạp credit" in kinds
    other = client.b.get(f"/api/app/w/{wid}/wallet/export.csv")
    assert other.status_code == 404


def test_csv_cells_cannot_run_formulas(client, db):
    wid = client.a.wid
    credit.topup(db, uuid.UUID(wid), 1, payment_id=None, note="=HYPERLINK(\"x\")")
    db.flush()
    text = client.a.get(f"/api/app/w/{wid}/wallet/export.csv").text
    assert "'=HYPERLINK" in text


def paid(db, wid, amount=199000, credits=240, plan="tron_goi_khoi_dau"):
    p = Payment(workspace_id=uuid.UUID(wid), code=uuid.uuid4().hex[:10].upper(), amount_vnd=amount, credits=credits,
                plan_id=plan, status="paid", paid_at=datetime.now(UTC))
    db.add(p)
    db.flush()
    return p


def test_payments_and_receipt(client, db):
    wid = client.a.wid
    p = paid(db, wid)
    db.add(Payment(workspace_id=uuid.UUID(wid), code="CHUATRA1", amount_vnd=5000, credits=5, status="pending"))
    db.flush()
    items = client.a.get(f"/api/app/w/{wid}/payments").json()["payments"]
    assert [i["id"] for i in items] == [str(p.id)]
    r = client.a.get(f"/api/app/w/{wid}/payments/{p.id}/receipt")
    assert r.status_code == 200
    rec = r.json()
    assert rec["amount_vnd"] == 199000 and rec["code"] == p.code and rec["shop_name"]
    assert rec["number"].startswith("PT-")
    assert "không phải hóa đơn" in rec["note"].lower()
    assert client.b.get(f"/api/app/w/{client.b.wid}/payments/{p.id}/receipt").status_code == 404
