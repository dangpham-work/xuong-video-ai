"""T6.1: duyệt kịch bản trước khi dựng (Figma khung 06)."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.saas import cleanup, jobs_sync
from app.xvai.saas.models import CreditLedger, Job

INPUTS = {"product_name": "Áo thun", "highlights": "mát", "variants": 2, "review_script": True}
SCRIPT = {"hooks": ["Đừng mua áo khi chưa xem video này", "Mặc cả ngày không bí"],
          "body": ["Mình mặc cả ngày không thấy bí.", "Đây là chiếc áo tốt nhất trong tủ.", "Giá chỉ 199k."],
          "cta": "Bấm giỏ hàng để chọn size nhé!", "caption": "Áo thun mặc là mê",
          "hashtags": ["#thoitrang", "#outfit", "#review"], "source": "mau"}


@pytest.fixture
def client(shops, db):
    from app.xvai.saas import routes_review

    shops.app.include_router(routes_review.router)
    return shops


def waiting_job(shops, db, c=None):
    """Job đã chạy tới trạm review và đang chờ duyệt (giả lập worker)."""
    c = c or shops.a
    r = c.post(f"/api/app/w/{c.wid}/jobs",
               data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(INPUTS, ensure_ascii=False)},
               files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    job_dir = shops.jobs_root / c.wid / jid
    ctx = JobContext.load(job_dir)
    for sid in ("ingest", "silence_cut", "scenes", "transcribe", "script", "compliance"):
        ctx.stations[sid] = StationState(status="done")
    ctx.stations["review"] = StationState(status="pending", notes=["Chờ bạn duyệt kịch bản"])
    ctx.data["script"] = dict(SCRIPT)
    ctx.data["compliance"] = {"mode": "canh_bao", "score": 90, "hits": []}
    ctx.data["review"] = {"waiting": True}
    ctx.save()
    jobs_sync.sync_job(db, job_dir)
    shops.started.clear()
    return jid, job_dir


def url(c, jid, tail=""):
    return f"/api/app/w/{c.wid}/jobs/{jid}/script{tail}"


def test_sync_marks_job_review(client, db):
    jid, _ = waiting_job(client, db)
    assert db.get(Job, uuid.UUID(jid)).status == "review"
    jobs = client.a.get(f"/api/app/w/{client.a.wid}/jobs").json()["jobs"]
    assert jobs[0]["status"] == "review"


def test_get_script_shows_hits_and_spoken_text(client, db):
    jid, _ = waiting_job(client, db)
    r = client.a.get(url(client.a, jid))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["waiting"] is True and body["max_hooks"] == 2
    assert body["script"]["hooks"] == SCRIPT["hooks"]
    hit = next(h for h in body["compliance"]["hits"] if h["field"] == "body")
    assert hit["index"] == 1 and hit["text"].lower() == "tốt nhất" and hit["replacement"]
    assert body["compliance"]["score"] < 100
    assert body["compliance"]["per_hook"] == [body["compliance"]["score"]] * 2
    spoken = {(s["field"], s["index"]): s["spoken"] for s in body["spoken"]}
    assert "một trăm chín mươi chín nghìn" in spoken[("body", 2)]


def test_put_script_saves_and_rescores(client, db):
    jid, job_dir = waiting_job(client, db)
    new = {k: v for k, v in SCRIPT.items() if k != "source"}
    new["body"] = ["Mình mặc cả ngày không thấy bí.", "Đây là chiếc áo rất đáng thử.", "Giá chỉ 199k."]
    r = client.a.put(url(client.a, jid), json=new)
    assert r.status_code == 200, r.text
    assert r.json()["compliance"]["score"] == 100
    saved = JobContext.load(job_dir).data
    assert saved["script"]["body"][1] == "Đây là chiếc áo rất đáng thử."
    assert saved["script"]["source"] == "mau"  # giữ nguồn kịch bản
    assert saved["compliance"]["score"] == 100


def test_put_script_rejects_more_hooks_than_paid(client, db):
    jid, _ = waiting_job(client, db)
    new = {k: v for k, v in SCRIPT.items() if k != "source"}
    new["hooks"] = ["Một", "Hai", "Ba"]
    r = client.a.put(url(client.a, jid), json=new)
    assert r.status_code == 422
    assert "2 câu mở đầu" in r.json()["detail"]


def test_put_script_rejects_too_long_hook(client, db):
    jid, _ = waiting_job(client, db)
    new = {k: v for k, v in SCRIPT.items() if k != "source"}
    new["hooks"] = ["a" * 200]
    assert client.a.put(url(client.a, jid), json=new).status_code == 422


def test_approve_resumes_job(client, db):
    jid, job_dir = waiting_job(client, db)
    r = client.a.post(url(client.a, jid, "/approve"))
    assert r.status_code == 200, r.text
    assert JobContext.load(job_dir).data["review"]["approved"] is True
    assert db.get(Job, uuid.UUID(jid)).status == "queued"
    assert client.started == [job_dir]
    # đã duyệt thì không sửa, không duyệt lại được
    assert client.a.post(url(client.a, jid, "/approve")).status_code == 409
    assert client.a.put(url(client.a, jid), json={k: v for k, v in SCRIPT.items() if k != "source"}).status_code == 409


def test_rewrite_resets_script_stations(client, db):
    jid, job_dir = waiting_job(client, db)
    r = client.a.post(url(client.a, jid, "/rewrite"))
    assert r.status_code == 200, r.text
    ctx = JobContext.load(job_dir)
    assert not {"script", "compliance", "review"} & set(ctx.stations)
    assert "script" not in ctx.data and "review" not in ctx.data
    assert ctx.stations["ingest"].status == "done"
    assert ctx.data["review_rewrites"] == 1
    assert client.started == [job_dir]


def test_rewrite_limit(client, db, monkeypatch):
    from app.xvai.saas import script_review

    monkeypatch.setitem(script_review.settings(), "max_rewrites", 1)
    jid, job_dir = waiting_job(client, db)
    ctx = JobContext.load(job_dir)
    ctx.data["review_rewrites"] = 1
    ctx.save()
    r = client.a.post(url(client.a, jid, "/rewrite"))
    assert r.status_code == 409 and "1 lần" in r.json()["detail"]


def test_other_shop_cannot_see_script(client, db):
    jid, _ = waiting_job(client, db)
    assert client.b.get(url(client.b, jid)).status_code == 404
    assert client.b.post(url(client.b, jid, "/approve")).status_code == 404


def test_not_waiting_job_has_no_editable_script(client, db):
    jid, job_dir = waiting_job(client, db)
    ctx = JobContext.load(job_dir)
    ctx.data["review"] = {"waiting": False, "approved": True}
    ctx.save()
    assert client.a.post(url(client.a, jid, "/approve")).status_code == 409


def test_waiting_review_counts_as_active_and_expires(client, db):
    jid, _ = waiting_job(client, db)
    job = db.get(Job, uuid.UUID(jid))
    job.created_at = datetime.now(UTC) - timedelta(hours=48)
    db.flush()
    report = cleanup.run(db, client.jobs_root)
    assert report["refunded"] == 1
    kinds = set(db.scalars(select(CreditLedger.kind).where(CreditLedger.job_id == job.id)).all())
    assert "release" in kinds


def test_open_api_never_waits_for_review(api, db):
    r = api.key_a.post("/api/open/v1/jobs",
                       data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(INPUTS, ensure_ascii=False)},
                       files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])
    assert r.status_code == 202, r.text
    ctx = JobContext.load(api.jobs_root / api.key_a.wid / r.json()["job_id"])
    assert ctx.inputs["review_script"] is False
