"""T5.3: Idempotency-Key và giới hạn job cùng lúc của API đối tác (Kế hoạch 5)."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session

from app.xvai.saas import credit
from app.xvai.saas.models import CreditLedger, IdempotencyKey, Job, Membership, Wallet, Workspace, User
from test.xvai.saas.test_open_api import err, post_job


def idem(c, key, **kw):
    return post_job(c, headers={"Idempotency-Key": key}, **kw)


def jobs(db):
    return db.scalar(select(func.count(Job.id)))


def test_same_key_twice_makes_one_job_and_one_charge(api, db):
    first = idem(api.key_a, "don-hang-42")
    second = idem(api.key_a, "don-hang-42")
    assert first.status_code == second.status_code == 202, second.text
    assert first.json() == second.json()
    assert second.headers["Idempotent-Replayed"] == "true"
    assert jobs(db) == 1 and len(api.started) == 1
    assert credit.balance_of(db, uuid.UUID(api.key_a.wid)) == 985


def test_same_key_other_body_is_409(api, db):
    idem(api.key_a, "k1")
    r = idem(api.key_a, "k1", inputs={"product_name": "Quần", "highlights": "bền"})
    assert r.status_code == 409 and err(r) == "idempotency_conflict"
    assert jobs(db) == 1


def test_keys_are_per_shop_and_failures_are_not_remembered(api, db):
    assert idem(api.key_a, "chung").status_code == 202
    assert idem(api.key_b, "chung").status_code == 202  # shop B dùng trùng khóa vẫn là yêu cầu riêng
    db.get(Wallet, uuid.UUID(api.key_a.wid)).balance = 0
    db.flush()
    assert idem(api.key_a, "het-tien").status_code == 402
    db.get(Wallet, uuid.UUID(api.key_a.wid)).balance = 100
    db.flush()
    assert idem(api.key_a, "het-tien").status_code == 202  # lỗi không bị nhớ: nạp tiền rồi thử lại được


def test_expired_key_can_be_reused(api, db):
    idem(api.key_a, "cu")
    db.execute(IdempotencyKey.__table__.update().values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    db.flush()
    r = idem(api.key_a, "cu")
    assert r.status_code == 202 and "Idempotent-Replayed" not in r.headers and jobs(db) == 2


def test_bad_key_is_422(api):
    r = idem(api.key_a, "x" * 200)
    assert r.status_code == 422 and err(r) == "invalid_input"


def test_cleanup_drops_expired_keys(api, db, tmp_path):
    from app.xvai.saas import cleanup

    idem(api.key_a, "a")
    idem(api.key_a, "b")
    db.execute(IdempotencyKey.__table__.update().where(IdempotencyKey.key == "a")
               .values(expires_at=datetime.now(UTC) - timedelta(minutes=1)))
    assert cleanup.run(db, tmp_path)["idempotency_removed"] == 1


# ---- giới hạn job cùng lúc ----

def test_ninth_active_job_is_429_without_charge(api, db):
    for _ in range(8):
        assert post_job(api.key_a).status_code == 202
    before = credit.balance_of(db, uuid.UUID(api.key_a.wid))
    r = post_job(api.key_a)
    assert r.status_code == 429 and err(r) == "concurrency_limit"
    assert credit.balance_of(db, uuid.UUID(api.key_a.wid)) == before and jobs(db) == 8
    # job xong hoặc lỗi thì nhả chỗ
    db.execute(Job.__table__.update().where(Job.id == db.scalar(select(Job.id).limit(1))).values(status="done"))
    db.flush()
    assert post_job(api.key_a).status_code == 202


def test_limit_holds_under_parallel_requests(migrated_url):
    """10 giao dịch song song (mỗi cái một kết nối riêng) không vượt 3 + 5 job đang chờ hoặc chạy."""
    from app.xvai.saas import job_service

    engine = create_engine(migrated_url, pool_size=12)
    with Session(engine) as s:
        user = User(email=f"song-song-{uuid.uuid4().hex[:6]}@vidu.vn", password_hash="x")
        ws = Workspace(name="Song song")
        s.add_all([user, ws])
        s.flush()
        s.add_all([Membership(user_id=user.id, workspace_id=ws.id, role="owner"), Wallet(workspace_id=ws.id, balance=0)])
        s.commit()
        ws_id, user_id = ws.id, user.id
    results: list[str] = []
    gate = threading.Barrier(10)

    def one():
        with Session(engine) as s:
            gate.wait()
            try:
                job_service.admit(s, ws_id, limit=8)
                s.add(Job(workspace_id=ws_id, user_id=user_id, recipe_id="ban_hang_tu_clip"))
                s.commit()
                results.append("ok")
            except job_service.ConcurrencyLimit:
                s.rollback()
                results.append("429")

    threads = [threading.Thread(target=one) for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    try:
        with Session(engine) as s:
            assert s.scalar(select(func.count(Job.id)).where(Job.workspace_id == ws_id)) == 8
        assert sorted(results) == ["429", "429"] + ["ok"] * 8
    finally:
        with Session(engine) as s:
            s.execute(delete(CreditLedger).where(CreditLedger.workspace_id == ws_id))
            s.execute(delete(Workspace).where(Workspace.id == ws_id))
            s.execute(delete(User).where(User.id == user_id))
            s.commit()
        engine.dispose()
