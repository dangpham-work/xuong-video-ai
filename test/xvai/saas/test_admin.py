"""T2.11: quản trị tối thiểu: job lỗi, tặng credit, khóa tài khoản, giao dịch chờ đối soát."""

import uuid

from app.xvai.saas import credit
from app.xvai.saas.models import Job, Payment, User


def _wallet(client):
    return client.get(f"/api/app/w/{client.wid}/wallet").json()["balance"]


def test_normal_user_cannot_use_admin(shops):
    for method, path in [("get", "/api/app/admin/costs"), ("get", "/api/app/admin/overview"), ("get", "/api/app/admin/users"),
                         ("post", "/api/app/admin/grant"), ("post", f"/api/app/admin/users/{uuid.uuid4()}/lock"),
                         ("post", f"/api/app/admin/payments/{uuid.uuid4()}/resolve")]:
        r = shops.a.get(path) if method == "get" else shops.a.post(path, json={})
        assert r.status_code == 403, (path, r.status_code)
        assert r.json()["detail"] == "Bạn không có quyền vào trang quản trị"
    assert shops.new_client().get("/api/app/admin/overview").status_code == 401


def test_me_shows_admin_role(shops):
    assert shops.make_admin().get("/api/app/auth/me").json()["role"] == "admin"


def test_grant_credit(shops):
    admin = shops.make_admin()
    r = admin.post("/api/app/admin/grant", json={"workspace_id": shops.a.wid, "amount": 25, "note": "Bù lỗi"})
    assert r.status_code == 200 and r.json()["balance"] == 1025
    assert _wallet(shops.a) == 1025
    ledger = shops.a.get(f"/api/app/w/{shops.a.wid}/wallet").json()["ledger"]
    assert ledger[0]["kind"] == "grant" and "Bù lỗi" in ledger[0]["note"]


def test_grant_rejects_bad_input(shops):
    admin = shops.make_admin()
    assert admin.post("/api/app/admin/grant", json={"workspace_id": shops.a.wid, "amount": 0, "note": "x"}).status_code == 422
    assert admin.post("/api/app/admin/grant", json={"workspace_id": shops.a.wid, "amount": 5, "note": "  "}).status_code == 422
    assert admin.post("/api/app/admin/grant", json={"workspace_id": str(uuid.uuid4()), "amount": 5, "note": "x"}).status_code == 404
    # trừ quá số dư: ví không được âm
    r = admin.post("/api/app/admin/grant", json={"workspace_id": shops.a.wid, "amount": -5000, "note": "x"})
    assert r.status_code == 409 and _wallet(shops.a) == 1000


def test_lock_and_unlock_user(shops, db):
    admin = shops.make_admin()
    uid = str(db.query(User).filter(User.email == "a@vidu.vn").one().id)
    assert admin.post(f"/api/app/admin/users/{uid}/lock", json={"locked": True}).json()["locked"] is True
    assert shops.a.get("/api/app/auth/me").status_code == 423
    assert admin.post(f"/api/app/admin/users/{uid}/lock", json={"locked": False}).json()["locked"] is False
    assert shops.a.get("/api/app/auth/me").status_code == 200


def test_admin_cannot_lock_self(shops, db):
    admin = shops.make_admin()
    uid = str(db.query(User).filter(User.email == "admin@vidu.vn").one().id)
    assert admin.post(f"/api/app/admin/users/{uid}/lock", json={"locked": True}).status_code == 409


def test_users_search(shops):
    admin = shops.make_admin()
    users = admin.get("/api/app/admin/users", params={"q": "a@vidu"}).json()["users"]
    assert [u["email"] for u in users] == ["a@vidu.vn"]
    assert users[0]["workspaces"][0]["balance"] == 1000 and users[0]["locked"] is False


def test_overview_lists_failed_jobs_and_review_payments(shops, db, make_job):
    from app.xvai.saas.models import Workspace

    admin = shops.make_admin()
    ws = db.get(Workspace, uuid.UUID(shops.a.wid))
    job = make_job(ws)
    db.get(Job, job.id).status = "failed"
    db.add(Payment(workspace_id=None, code="RV999", amount_vnd=70000, credits=0, status="review", provider_tx_id="999"))
    db.flush()
    data = admin.get("/api/app/admin/overview").json()
    assert [j["id"] for j in data["failed_jobs"]] == [str(job.id)]
    assert data["failed_jobs"][0]["workspace_name"] == ws.name
    assert [p["code"] for p in data["review_payments"]] == ["RV999"]


def test_resolve_review_payment_credits_workspace_once(shops, db):
    admin = shops.make_admin()
    pay = Payment(workspace_id=None, code="RV1000", amount_vnd=70000, credits=0, status="review", provider_tx_id="1000")
    db.add(pay)
    db.flush()
    url = f"/api/app/admin/payments/{pay.id}/resolve"
    r = admin.post(url, json={"workspace_id": shops.b.wid, "credits": 70})
    assert r.status_code == 200 and r.json()["status"] == "paid"
    assert _wallet(shops.b) == 1070 and credit.balance_of(db, uuid.UUID(shops.b.wid)) == 1070
    assert admin.post(url, json={"workspace_id": shops.b.wid, "credits": 70}).status_code == 409
    assert _wallet(shops.b) == 1070


def test_costs_show_margin_from_charged_credit(shops, db, make_workspace, make_job, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai import cost
    from app.xvai.pipeline.context import JobContext

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path)
    ws = make_workspace(balance=100)
    done, failed = make_job(ws), make_job(ws)
    for job in (done, failed):
        credit.hold(db, ws.id, job.id, 10)
    credit.settle_job(db, done.id, "done", 8)  # giữ 10, thu 8
    db.get(Job, failed.id).status = "failed"  # còn giữ credit, chưa phải doanh thu
    db.flush()
    cost.record(JobContext.create(tmp_path / str(ws.id), {}, job_id=str(done.id)), "motion", "motion", usd=0.1)
    data = shops.make_admin().get("/api/app/admin/costs").json()
    by_id = {j["id"]: j for j in data["jobs"]}
    chi = round(0.1 * cost.load_prices()["usd_to_vnd"])
    assert by_id[str(done.id)]["revenue_vnd"] == 8000
    assert by_id[str(done.id)]["margin_vnd"] == 8000 - chi
    assert by_id[str(failed.id)]["revenue_vnd"] == 0
    assert data["total"]["margin_vnd"] == sum(j["margin_vnd"] for j in data["jobs"])
