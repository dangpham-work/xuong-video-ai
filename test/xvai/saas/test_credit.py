"""T2.4: ví và sổ credit (Kế hoạch 2, mục 3.2 và mục 5, dòng 1 và 5)."""

import random
import threading
import uuid

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.xvai.saas import credit
from app.xvai.saas.models import CreditLedger, Job, Wallet


def balance(db, ws):
    db.expire_all()
    return db.scalar(select(Wallet.balance).where(Wallet.workspace_id == ws.id))


def ledger(db, job, kind):
    return db.scalars(select(CreditLedger).where(CreditLedger.job_id == job.id, CreditLedger.kind == kind)).all()


def test_estimate_from_yaml():
    assert credit.estimate("ban_hang_tu_clip", {"variants": 3, "duration": 30}) == 15


def test_estimate_longer_video():
    assert credit.estimate("ban_hang_tu_clip", {"variants": 1, "duration": 45}) == 8
    assert credit.estimate("ban_hang_tu_clip", {"variants": 1, "duration": 90}) == 11


def test_estimate_option_transcribe():
    assert credit.estimate("ban_hang_tu_clip", {"variants": 1, "duration": 30, "transcribe": True}) == 7


def test_estimate_defaults_from_recipe():
    assert credit.estimate("ban_hang_tu_clip", {}) == 15  # mặc định 3 phiên bản, 30 giây


def test_estimate_unknown_recipe():
    with pytest.raises(credit.PriceNotFound):
        credit.estimate("khong_co", {})


def test_hold_deducts_immediately(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    assert balance(db, ws) == 5
    assert ledger(db, job, "hold")[0].delta == -15
    assert db.get(Job, job.id).credits_held == 15


def test_hold_insufficient_raises_and_writes_nothing(db, make_workspace, make_job):
    ws = make_workspace(balance=5)
    job = make_job(ws)
    with pytest.raises(credit.InsufficientCredit):
        credit.hold(db, ws.id, job.id, 15)
    assert balance(db, ws) == 5
    assert ledger(db, job, "hold") == []


def test_hold_twice_is_noop(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.hold(db, ws.id, job.id, 15)
    assert balance(db, ws) == 5 and len(ledger(db, job, "hold")) == 1


def test_system_error_refunds_all(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.settle_job(db, job.id, "system_error", 0)
    assert balance(db, ws) == 20
    assert db.get(Job, job.id).status == "failed" and db.get(Job, job.id).failure_kind == "system"


def test_input_error_refunds_all_in_phase2(db, make_workspace, make_job):
    """Mục 6 dòng 4: GĐ2 hoàn 100% cả khi lỗi do đầu vào."""
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.settle_job(db, job.id, "input_error", 0)
    assert balance(db, ws) == 20 and db.get(Job, job.id).failure_kind == "user"


def test_done_captures_actual_and_releases_rest(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.settle_job(db, job.id, "done", 10)
    assert balance(db, ws) == 10
    assert ledger(db, job, "release")[0].delta == 5
    assert ledger(db, job, "capture")[0].delta == 0  # ghi nhận, tiền đã trừ lúc hold
    assert db.get(Job, job.id).status == "done"


def test_done_actual_never_exceeds_hold(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.settle_job(db, job.id, "done", 99)
    assert balance(db, ws) == 5 and ledger(db, job, "release") == []


def test_release_is_idempotent(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.hold(db, ws.id, job.id, 15)
    credit.settle_job(db, job.id, "system_error", 0)
    credit.settle_job(db, job.id, "system_error", 0)
    credit.settle_job(db, job.id, "done", 15)
    assert balance(db, ws) == 20 and len(ledger(db, job, "release")) == 1 and ledger(db, job, "capture") == []


def test_settle_without_hold_is_noop(db, make_workspace, make_job):
    ws = make_workspace(balance=20)
    job = make_job(ws)
    credit.settle_job(db, job.id, "done", 10)
    assert balance(db, ws) == 20


def test_grant_adds_and_logs(db, make_workspace, make_user):
    ws = make_workspace(balance=0)
    admin = make_user()
    credit.grant(db, ws.id, 30, "Tặng dùng thử", admin.id)
    row = db.scalars(select(CreditLedger).where(CreditLedger.kind == "grant")).one()
    assert balance(db, ws) == 30 and row.delta == 30 and str(admin.id) in row.note


def test_grant_cannot_make_balance_negative(db, make_workspace, make_user):
    ws = make_workspace(balance=5)
    with pytest.raises(credit.InsufficientCredit):
        credit.grant(db, ws.id, -10, "Trừ nhầm", make_user().id)


def test_ledger_sum_equals_balance(db, make_workspace, make_job):
    ws = make_workspace(balance=0)
    credit.topup(db, ws.id, 500, payment_id=None)
    rng = random.Random(7)
    jobs = []
    for _ in range(200):
        op = rng.random()
        if op < 0.5 or not jobs:
            j = make_job(ws)
            try:
                credit.hold(db, ws.id, j.id, rng.randint(1, 20))
                jobs.append(j)
            except credit.InsufficientCredit:
                pass
        else:
            j = rng.choice(jobs)
            credit.settle_job(db, j.id, rng.choice(["done", "system_error", "input_error"]), rng.randint(0, 20))
    total = db.scalar(select(func.sum(CreditLedger.delta)).where(CreditLedger.workspace_id == ws.id))
    assert total == balance(db, ws) >= 0


@pytest.fixture
def committed_workspace(migrated_url):
    """Workspace đã commit thật (test đồng thời cần hai kết nối riêng)."""
    from app.xvai.saas.models import Membership, User, Workspace

    engine = create_engine(migrated_url)
    with Session(engine) as s:
        user = User(email=f"c{uuid.uuid4().hex[:8]}@vidu.vn", password_hash="x")
        ws = Workspace(name="Shop đồng thời")
        s.add_all([user, ws])
        s.flush()
        s.add_all([Membership(user_id=user.id, workspace_id=ws.id, role="owner"), Wallet(workspace_id=ws.id, balance=15)])
        jobs = [Job(workspace_id=ws.id, user_id=user.id, recipe_id="ban_hang_tu_clip") for _ in range(2)]
        s.add_all(jobs)
        s.commit()
        ids = (ws.id, [j.id for j in jobs])
    yield engine, ids
    with Session(engine) as s:
        s.execute(Wallet.__table__.delete().where(Wallet.workspace_id == ids[0]))
        s.execute(CreditLedger.__table__.delete().where(CreditLedger.workspace_id == ids[0]))
        s.execute(Job.__table__.delete().where(Job.workspace_id == ids[0]))
        s.execute(Membership.__table__.delete().where(Membership.workspace_id == ids[0]))
        s.execute(Workspace.__table__.delete().where(Workspace.id == ids[0]))
        s.commit()
    engine.dispose()


def test_concurrent_jobs_never_overdraw(committed_workspace):
    """Số dư 15, hai job mỗi job 15 chạy song song: đúng một job giữ được credit."""
    engine, (ws_id, job_ids) = committed_workspace
    barrier = threading.Barrier(2)
    results = []

    def worker(job_id):
        with Session(engine) as s:
            barrier.wait()
            try:
                credit.hold(s, ws_id, job_id, 15)
                s.commit()
                results.append("ok")
            except credit.InsufficientCredit:
                s.rollback()
                results.append("402")

    threads = [threading.Thread(target=worker, args=(j,)) for j in job_ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["402", "ok"]
    with Session(engine) as s:
        assert s.scalar(select(Wallet.balance).where(Wallet.workspace_id == ws_id)) == 0
