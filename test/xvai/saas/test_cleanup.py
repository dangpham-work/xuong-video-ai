"""T2.8: dọn file trung gian, video quá hạn lưu, hủy job lỗi quá hạn và hoàn credit."""

import os
import time
import uuid
from datetime import UTC, datetime, timedelta

from app.xvai.saas import cleanup, credit
from app.xvai.saas.models import Job, Workspace

DAY = 86400


def _job(db, make_workspace, make_job, root, plan="le", age_days=0.0, status="done"):
    ws = make_workspace(balance=20)
    db.get(Workspace, ws.id).plan = plan
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 10)
    db.get(Job, job.id).status = status
    db.get(Job, job.id).created_at = datetime.now(UTC) - timedelta(days=age_days)
    db.flush()
    d = root / str(ws.id) / str(job.id)
    for sub in ("workspace_temp", "output"):
        (d / sub).mkdir(parents=True)
        (d / sub / "f.bin").write_bytes(b"x")
    old = time.time() - age_days * DAY
    for p in (d / "workspace_temp", d / "output", d / "workspace_temp" / "f.bin", d / "output" / "f.bin"):
        os.utime(p, (old, old))
    return ws, job, d


def test_cleanup_removes_temp_after_7_days(db, make_workspace, make_job, tmp_path):
    _, _, d = _job(db, make_workspace, make_job, tmp_path, age_days=8)
    _, _, fresh = _job(db, make_workspace, make_job, tmp_path, age_days=1)
    report = cleanup.run(db, tmp_path)
    assert not (d / "workspace_temp").exists() and (fresh / "workspace_temp").exists()
    assert report["temp_removed"] == 1


def test_cleanup_keeps_output_within_plan_retention(db, make_workspace, make_job, tmp_path):
    _, _, le_old = _job(db, make_workspace, make_job, tmp_path, plan="le", age_days=8)
    _, _, thang = _job(db, make_workspace, make_job, tmp_path, plan="thang", age_days=8)
    _, _, thang_old = _job(db, make_workspace, make_job, tmp_path, plan="thang", age_days=31)
    cleanup.run(db, tmp_path)
    assert not (le_old / "output").exists()
    assert (thang / "output").exists() and not (thang_old / "output").exists()


def test_failed_job_refunded_after_24h(db, make_workspace, make_job, tmp_path):
    ws, job, _ = _job(db, make_workspace, make_job, tmp_path, age_days=2, status="failed")
    report = cleanup.run(db, tmp_path)
    assert credit.balance_of(db, ws.id) == 20 and report["refunded"] == 1


def test_recent_failed_job_keeps_hold(db, make_workspace, make_job, tmp_path):
    ws, _, _ = _job(db, make_workspace, make_job, tmp_path, age_days=0.5, status="failed")
    cleanup.run(db, tmp_path)
    assert credit.balance_of(db, ws.id) == 10


def test_cleanup_ignores_unknown_dirs(db, tmp_path):
    (tmp_path / "khong-phai-uuid" / str(uuid.uuid4())).mkdir(parents=True)
    cleanup.run(db, tmp_path)  # không lỗi


def test_customer_uploads_removed_with_temp(db, make_workspace, make_job, tmp_path):
    _, _, old = _job(db, make_workspace, make_job, tmp_path, age_days=8)
    _, _, fresh = _job(db, make_workspace, make_job, tmp_path, age_days=1)
    for d in (old, fresh):
        (d / "uploads").mkdir()
    cleanup.run(db, tmp_path)
    assert not (old / "uploads").exists() and (fresh / "uploads").exists()
