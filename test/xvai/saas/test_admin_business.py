"""T6.11: trang Quản trị kinh doanh (Figma khung 14) và máy GPU."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.xvai.saas import credit
from app.xvai.saas.models import Job, Payment


@pytest.fixture
def setup(shops, db, make_workspace, make_job, monkeypatch, tmp_path):
    from app.xvai import api as xvai_api
    from app.xvai import cost
    from app.xvai.pipeline.context import JobContext

    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path)
    ws = make_workspace(balance=100)
    done, failed, old = make_job(ws), make_job(ws), make_job(ws)
    for job in (done, failed, old):
        credit.hold(db, ws.id, job.id, 10)
    credit.settle_job(db, done.id, "done", 8)
    credit.settle_job(db, old.id, "done", 10)
    db.get(Job, failed.id).status = "failed"
    db.get(Job, old.id).created_at = datetime.now(UTC) - timedelta(days=10)
    db.add(Payment(workspace_id=ws.id, code="DTHU" + uuid.uuid4().hex[:6].upper(), amount_vnd=199000, credits=240,
                   status="paid", paid_at=datetime.now(UTC)))
    db.flush()
    cost.record(JobContext.create(tmp_path / str(ws.id), {}, job_id=str(done.id)), "motion", "motion", usd=0.1)
    chi = round(0.1 * cost.load_prices()["usd_to_vnd"])
    return {"admin": shops.make_admin(), "ws": ws, "chi": chi, "shops": shops}


def test_business_today(setup):
    r = setup["admin"].get("/api/app/admin/business?days=1")
    assert r.status_code == 200, r.text
    body = r.json()
    t = body["total"]
    assert t["revenue_vnd"] == 8000 and t["cost_vnd"] == setup["chi"] and t["margin_vnd"] == 8000 - setup["chi"]
    assert t["failed_jobs"] == 1 and t["done_jobs"] == 1
    assert t["cash_in_vnd"] == 199000
    assert len(body["series"]) == 1 and body["series"][0]["revenue_vnd"] == 8000
    shop = body["shops"][0]
    assert shop["workspace_id"] == str(setup["ws"].id) and shop["margin_vnd"] == 8000 - setup["chi"]


def test_business_30_days_includes_old(setup):
    body = setup["admin"].get("/api/app/admin/business?days=30").json()
    assert body["total"]["revenue_vnd"] == 18000
    assert len(body["series"]) == 30


def test_business_rejects_other_ranges_and_non_admin(setup):
    assert setup["admin"].get("/api/app/admin/business?days=5").status_code == 422
    assert setup["shops"].a.get("/api/app/admin/business?days=7").status_code == 403


def test_gpu_status_not_configured(setup, monkeypatch):
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    body = setup["admin"].get("/api/app/admin/gpu").json()
    assert body["configured"] is False
    assert setup["admin"].post("/api/app/admin/gpu/stop").status_code == 409


def test_gpu_status_and_stop(setup, monkeypatch):
    from app.xvai import gpu_pod

    monkeypatch.setenv("RUNPOD_API_KEY", "khoa-thu")
    monkeypatch.setenv("XVAI_RUNPOD_POD_ID", "pod123")
    calls = []

    def fake(method, path="", body=None):
        calls.append((method, path, body))
        return {"status": "RUNNING", "costPerHr": 0.44}

    monkeypatch.setattr(gpu_pod, "_request", fake)
    body = setup["admin"].get("/api/app/admin/gpu").json()
    assert body["configured"] is True and body["status"] == "RUNNING" and body["cost_per_hour_usd"] == 0.44
    r = setup["admin"].post("/api/app/admin/gpu/stop")
    assert r.status_code == 200, r.text
    assert ("POST", "/action", {"action": "stop"}) in calls
    assert setup["shops"].a.post("/api/app/admin/gpu/stop").status_code == 403


def test_gpu_stop_refused_while_job_uses_it(setup, monkeypatch):
    import fcntl

    from app.xvai import gpu_pod

    monkeypatch.setenv("RUNPOD_API_KEY", "khoa-thu")
    monkeypatch.setenv("XVAI_RUNPOD_POD_ID", "pod123")
    monkeypatch.setattr(gpu_pod, "_request", lambda *a, **k: {"status": "RUNNING"})
    with open(gpu_pod._lock_path(), "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_SH)  # một job đang gọi GPU
        r = setup["admin"].post("/api/app/admin/gpu/stop")
    assert r.status_code == 409
