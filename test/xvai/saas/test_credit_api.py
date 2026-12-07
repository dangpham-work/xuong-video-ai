"""T2.4: credit trong API tạo job, chạy tiếp, hủy, ví; quyết toán khi job kết thúc."""

import json
import uuid

import pytest
from sqlalchemy import select

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.saas import credit, jobs_sync
from app.xvai.saas.models import CreditLedger, Job

INPUTS = {"product_name": "Áo thun", "highlights": "mát"}


def post_job(c, inputs=INPUTS):
    return c.post(f"/api/app/w/{c.wid}/jobs",
                  data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs, ensure_ascii=False)},
                  files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])


def fund(db, c, amount):
    credit.topup(db, uuid.UUID(c.wid), amount, payment_id=None)


@pytest.fixture
def shops(shops, db):
    """Như fixture `shops` nhưng ví A, B về 0 (test credit tự nạp số cần)."""
    from app.xvai.saas.models import Wallet

    for c in (shops.a, shops.b):
        db.get(Wallet, uuid.UUID(c.wid)).balance = 0
        db.query(CreditLedger).filter(CreditLedger.workspace_id == uuid.UUID(c.wid)).delete()
    db.flush()
    return shops


def bal(c):
    return c.get(f"/api/app/w/{c.wid}/wallet").json()["balance"]


def test_insufficient_returns_402_and_creates_nothing(shops, db):
    r = post_job(shops.a)
    assert r.status_code == 402
    assert "15 credit" in r.json()["detail"]
    assert db.scalar(select(Job.id)) is None
    assert not (shops.jobs_root / shops.a.wid).exists() or not any((shops.jobs_root / shops.a.wid).iterdir())
    assert shops.started == []


def test_create_job_holds_estimate(shops, db):
    fund(db, shops.a, 20)
    job = post_job(shops.a).json()["job_id"]
    assert bal(shops.a) == 5
    assert db.get(Job, uuid.UUID(job)).credits_held == 15


def test_estimate_endpoint(shops):
    r = shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/estimate",
                     json={"recipe_id": "ban_hang_tu_clip", "inputs": {"variants": 2, "duration": 60}})
    assert r.json() == {"credits": 16, "balance": 0, "enough": False}


def test_wallet_shows_ledger(shops, db):
    fund(db, shops.a, 20)
    post_job(shops.a)
    w = shops.a.get(f"/api/app/w/{shops.a.wid}/wallet").json()
    assert w["balance"] == 5 and [e["kind"] for e in w["ledger"]] == ["hold", "topup"]


def test_resume_does_not_double_hold(shops, db):
    fund(db, shops.a, 40)
    job = post_job(shops.a).json()["job_id"]
    db.get(Job, uuid.UUID(job)).status = "failed"
    db.flush()
    assert shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/{job}/resume").status_code == 200
    holds = db.scalars(select(CreditLedger).where(CreditLedger.job_id == uuid.UUID(job), CreditLedger.kind == "hold"))
    assert len(holds.all()) == 1 and bal(shops.a) == 25


def test_cancel_failed_job_refunds_and_blocks_resume(shops, db):
    fund(db, shops.a, 20)
    job = post_job(shops.a).json()["job_id"]
    db.get(Job, uuid.UUID(job)).status = "failed"
    db.flush()
    assert shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/{job}/cancel").status_code == 200
    assert bal(shops.a) == 20
    assert shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/{job}/resume").status_code == 409


def test_cannot_cancel_finished_job(shops, db):
    fund(db, shops.a, 20)
    job = post_job(shops.a).json()["job_id"]
    credit.settle_job(db, uuid.UUID(job), "done", 15)
    assert shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/{job}/cancel").status_code == 409
    assert bal(shops.a) == 5


def _finish(job_dir, status):
    from app.xvai.saas.jobs_sync import expected_steps

    ctx = JobContext.load(job_dir)
    for name in expected_steps(ctx):
        ctx.stations[name] = StationState(status="done")
    ctx.stations["render"] = StationState(status=status, error="hỏng" if status == "failed" else None)
    ctx.save()
    return ctx


def test_sync_done_job_captures(shops, db):
    fund(db, shops.a, 20)
    job = post_job(shops.a).json()["job_id"]
    job_dir = shops.jobs_root / shops.a.wid / job
    _finish(job_dir, "done")
    jobs_sync.sync_job(db, job_dir)
    assert db.get(Job, uuid.UUID(job)).status == "done" and bal(shops.a) == 5


def test_sync_failed_job_keeps_hold_until_cancel(shops, db):
    fund(db, shops.a, 20)
    job = post_job(shops.a).json()["job_id"]
    job_dir = shops.jobs_root / shops.a.wid / job
    _finish(job_dir, "failed")
    jobs_sync.sync_job(db, job_dir)
    assert db.get(Job, uuid.UUID(job)).status == "failed" and bal(shops.a) == 5


def test_sync_ignores_legacy_job_without_row(db, tmp_path):
    ctx = JobContext.create(tmp_path, {}, recipe_id="ban_hang_tu_clip")
    jobs_sync.sync_job(db, ctx.job_dir)  # job của /api/v1/xvai: không có dòng jobs, không lỗi
