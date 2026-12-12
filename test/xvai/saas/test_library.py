"""T6.4: thư viện video và trang Tổng quan (Figma khung 03, 09)."""

import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.pipeline.recipe import load_recipe
from app.xvai.saas import jobs_sync
from app.xvai.saas.models import CreditLedger, Job, Workspace


def monthly(db, c):
    """Mua gói tháng thật thì `plans` đặt `plan = "thang"` (video lưu 30 ngày)."""
    db.get(Workspace, uuid.UUID(c.wid)).plan = "thang"
    db.flush()


def new_job(shops, name="Áo thun cotton", c=None):
    c = c or shops.a
    r = c.post(f"/api/app/w/{c.wid}/jobs",
               data={"recipe_id": "ban_hang_tu_clip",
                     "inputs": json.dumps({"product_name": name, "highlights": "mát", "price": "199k"},
                                          ensure_ascii=False)},
               files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    return jid, shops.jobs_root / c.wid / jid


def finish(db, job_dir, upto=None):
    ctx = JobContext.load(job_dir)
    steps = [s.id or s.use for s in load_recipe("ban_hang_tu_clip").steps]
    for sid in steps[: steps.index(upto) if upto else len(steps)]:
        ctx.stations[sid] = StationState(status="done")
    if upto:
        ctx.stations[upto] = StationState(status="running")
    else:
        out = job_dir / "output"
        out.mkdir(exist_ok=True)
        for n in ("v1.mp4", "v2.mp4", "v1.jpg"):
            (out / n).write_bytes(b"x")
        ctx.data["render"] = {"videos": [{}, {}]}
        ctx.data["export"] = {"files": ["v1.jpg", "v1.mp4", "v2.mp4"]}
    ctx.save()
    jobs_sync.sync_job(db, job_dir)


def jobs(c, **params):
    r = c.get(f"/api/app/w/{c.wid}/jobs", params=params)
    assert r.status_code == 200, r.text
    return r.json()["jobs"]


def test_list_has_title_progress_and_expiry(shops, db):
    monthly(db, shops.a)
    jid, job_dir = new_job(shops)
    finish(db, job_dir, upto="tts")
    row = jobs(shops.a)[0]
    assert row["title"] == "Áo thun cotton" and row["price"] == "199k"
    assert row["recipe_title"] == "Video bán hàng từ clip thật"
    steps = len(load_recipe("ban_hang_tu_clip").steps)
    assert row["progress"] == {"done": steps - 5, "total": steps, "current": "tts"}
    assert row["videos"] == 0 and row["poster"] is None

    finish(db, job_dir)
    row = jobs(shops.a)[0]
    assert row["status"] == "done" and row["videos"] == 2 and row["poster"] == "v1.jpg"
    created = datetime.fromisoformat(row["created_at"])
    assert datetime.fromisoformat(row["expires_at"]) - created == timedelta(days=30)  # shop có gói tháng


def test_search_filter_and_expiring(shops, db):
    monthly(db, shops.a)
    a, a_dir = new_job(shops, "Áo thun cotton")
    b, b_dir = new_job(shops, "Son lì số 5")
    finish(db, a_dir)
    finish(db, b_dir)
    # Trong test hai job chung một transaction nên trùng created_at: đặt rõ để thứ tự "mới trước" là chắc.
    db.get(Job, uuid.UUID(a)).created_at = datetime.now(UTC) - timedelta(minutes=1)
    db.flush()
    assert [j["id"] for j in jobs(shops.a, q="son li")] == []  # có dấu khác không dấu: tìm theo chữ gõ
    assert [j["id"] for j in jobs(shops.a, q="SON LÌ")] == [b]
    assert [j["id"] for j in jobs(shops.a, recipe="ban_hang_tu_clip")] == [b, a]
    assert jobs(shops.a, recipe="cat_livestream") == []
    db.get(Job, uuid.UUID(a)).created_at = datetime.now(UTC) - timedelta(days=28)
    db.flush()
    expiring = jobs(shops.a, expiring="1")
    assert [j["id"] for j in expiring] == [a] and expiring[0]["days_left"] == 2


def test_cancelled_shows_as_cancelled(shops, db):
    jid, _ = new_job(shops)
    assert shops.a.post(f"/api/app/w/{shops.a.wid}/jobs/{jid}/cancel").status_code == 200
    assert jobs(shops.a)[0]["status"] == "cancelled"


def test_delete_done_job_removes_files_and_hides(shops, db):
    jid, job_dir = new_job(shops)
    finish(db, job_dir)
    r = shops.a.delete(f"/api/app/w/{shops.a.wid}/jobs/{jid}")
    assert r.status_code == 204
    assert not job_dir.exists()
    assert jobs(shops.a) == []
    assert shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{jid}").status_code == 404


def test_delete_unsettled_job_refunds(shops, db):
    before = shops.a.get(f"/api/app/w/{shops.a.wid}/wallet").json()["balance"]
    jid, _ = new_job(shops)
    assert shops.a.delete(f"/api/app/w/{shops.a.wid}/jobs/{jid}").status_code == 204
    assert shops.a.get(f"/api/app/w/{shops.a.wid}/wallet").json()["balance"] == before
    kinds = db.scalars(select(CreditLedger.kind).where(CreditLedger.job_id == uuid.UUID(jid))).all()
    assert "release" in kinds


def test_delete_running_job_refused(shops, db):
    from app.xvai.pipeline.context import job_lock

    jid, job_dir = new_job(shops)
    with job_lock(job_dir):
        assert shops.a.delete(f"/api/app/w/{shops.a.wid}/jobs/{jid}").status_code == 409


def test_other_shop_cannot_delete(shops, db):
    jid, job_dir = new_job(shops)
    assert shops.b.delete(f"/api/app/w/{shops.b.wid}/jobs/{jid}").status_code == 404
    assert job_dir.exists()
