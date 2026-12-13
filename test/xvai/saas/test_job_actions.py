"""T6.2 sửa nhanh, T6.3 hủy khi đang chạy, đổi giọng, email báo xong (Figma khung 07, 07b, 08)."""

import json
import uuid

import pytest
from sqlalchemy import select

from app.xvai.pipeline.context import CANCEL_FILE, JobContext, StationState, job_lock
from app.xvai.pipeline.recipe import load_recipe
from app.xvai.saas import jobs_sync
from app.xvai.saas.models import CreditLedger, Job

INPUTS = {"product_name": "Áo thun", "highlights": "mát", "variants": 2, "price": "199k"}
SCRIPT = {"hooks": ["Đừng mua áo khi chưa xem video này", "Mặc cả ngày không bí"],
          "body": ["Mình mặc cả ngày không thấy bí.", "Cổ áo không bai.", "Giá chỉ 199k."],
          "cta": "Bấm giỏ hàng để chọn size nhé!", "caption": "Áo thun mặc là mê",
          "hashtags": ["#thoitrang", "#outfit", "#review"], "source": "mau"}


@pytest.fixture
def client(shops):
    from app.xvai.saas import routes_review

    shops.app.include_router(routes_review.router)
    return shops


def new_job(shops, c=None, inputs=INPUTS):
    c = c or shops.a
    r = c.post(f"/api/app/w/{c.wid}/jobs",
               data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs, ensure_ascii=False)},
               files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    shops.started.clear()
    return jid, shops.jobs_root / c.wid / jid


def finish(db, job_dir, failed_at=None):
    """Giả lập worker chạy xong (hoặc lỗi ở `failed_at`)."""
    ctx = JobContext.load(job_dir)
    ctx.data["script"] = dict(SCRIPT)
    for step in load_recipe("ban_hang_tu_clip").steps:
        sid = step.id or step.use
        if sid == failed_at:
            ctx.stations[sid] = StationState(status="failed", error="Máy đọc giọng bận")
            break
        ctx.stations[sid] = StationState(status="done", notes=[f"xong {sid}"], ended_at="2026-12-12T02:00:00+00:00")
    if failed_at is None:
        out = job_dir / "output"
        out.mkdir(exist_ok=True)
        for name in ("v1.mp4", "v2.mp4", "v1.jpg", "caption.txt"):
            (out / name).write_bytes(b"x")
        ctx.data["render"] = {"videos": [{}, {}]}
        ctx.data["export"] = {"files": ["caption.txt", "v1.jpg", "v1.mp4", "v2.mp4"]}
    ctx.save()
    jobs_sync.sync_job(db, job_dir)


def bal(c):
    return c.get(f"/api/app/w/{c.wid}/wallet").json()["balance"]


# --- T6.2 Sửa nhanh ---

def quick(c, jid, **body):
    script = {k: v for k, v in SCRIPT.items() if k != "source"}
    return c.post(f"/api/app/w/{c.wid}/jobs/{jid}/quick-edit", json={"script": script, **body})


def test_quick_edit_rerenders_from_tts_without_charging(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    before = bal(client.a)
    script = {k: v for k, v in SCRIPT.items() if k != "source"}
    script["hooks"] = ["Câu mở đầu mới", "Mặc cả ngày không bí"]
    r = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/quick-edit", json={"script": script, "price": "179k"})
    assert r.status_code == 200, r.text
    ctx = JobContext.load(job_dir)
    assert ctx.data["script"]["hooks"][0] == "Câu mở đầu mới"
    assert ctx.inputs["price"] == "179k"
    assert ctx.stations["compliance"].status == "done"  # trạm trước tts giữ nguyên
    assert not {"tts", "caption", "plan_sales", "render", "export"} & set(ctx.stations)
    assert "render" not in ctx.data and not (job_dir / "output" / "v1.mp4").exists()
    assert ctx.data["quick_edit"]["count"] == 1
    assert db.get(Job, uuid.UUID(jid)).status == "queued"
    assert client.started == [job_dir]
    assert bal(client.a) == before  # không trừ thêm

    finish(db, job_dir)  # dựng lại xong
    assert db.get(Job, uuid.UUID(jid)).status == "done"
    assert bal(client.a) == before
    captures = db.scalars(select(CreditLedger).where(CreditLedger.job_id == uuid.UUID(jid),
                                                     CreditLedger.kind == "capture")).all()
    assert len(captures) == 1


def test_quick_edit_limit_and_state(client, db, monkeypatch):
    from app.xvai.saas import quick_edit

    monkeypatch.setitem(quick_edit.settings(), "max_edits", 1)
    jid, job_dir = new_job(client)
    assert quick(client.a, jid).status_code == 409  # chưa xong
    finish(db, job_dir)
    assert quick(client.a, jid).status_code == 200
    finish(db, job_dir)
    r = quick(client.a, jid)
    assert r.status_code == 409 and "1 lần" in r.json()["detail"]


def test_quick_edit_rejects_more_hooks_and_bad_price(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    script = {k: v for k, v in SCRIPT.items() if k != "source"}
    script["hooks"] = ["a", "b", "c"]
    assert client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/quick-edit", json={"script": script}).status_code == 422
    assert quick(client.a, jid, price="x" * 200).status_code == 422


def test_quick_edit_other_shop_404(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    assert quick(client.b, jid).status_code == 404


def test_quick_edit_failed_rerender_can_resume(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    assert quick(client.a, jid).status_code == 200
    finish(db, job_dir, failed_at="tts")
    assert db.get(Job, uuid.UUID(jid)).status == "failed"
    r = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/resume")
    assert r.status_code == 200, r.text


def test_script_view_available_after_done(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    r = client.a.get(f"/api/app/w/{client.a.wid}/jobs/{jid}/script")
    assert r.status_code == 200 and r.json()["waiting"] is False
    assert r.json()["quick_edits_left"] >= 1


# --- T6.3 Hủy khi đang chạy, đổi giọng ---

def test_cancel_queued_job_refunds_now(client, db):
    before = bal(client.a)
    jid, job_dir = new_job(client)
    r = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/cancel")
    assert r.status_code == 200, r.text
    assert bal(client.a) == before
    assert (job_dir / CANCEL_FILE).exists()
    job = client.a.get(f"/api/app/w/{client.a.wid}/jobs/{jid}").json()
    assert job["cancelled"] is True


def test_cancel_running_job_refunds_when_worker_stops(client, db):
    before = bal(client.a)
    jid, job_dir = new_job(client)
    with job_lock(job_dir):  # worker đang giữ job
        r = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/cancel")
        assert r.status_code == 202 and r.json()["status"] == "cancelling"
        assert bal(client.a) < before
    jobs_sync.sync_job(db, job_dir)  # worker dừng rồi đồng bộ
    assert bal(client.a) == before
    assert db.get(Job, uuid.UUID(jid)).status == "failed"


def test_runner_stops_before_next_station_when_cancelled(tmp_path):
    from app.xvai.pipeline.recipe import Recipe
    from app.xvai.pipeline.runner import JobCancelled, run_recipe

    r = Recipe.model_validate({"id": "t", "title": "T", "inputs": [], "steps": [{"use": "review"}]})
    ctx = JobContext.create(tmp_path, {})
    (ctx.job_dir / CANCEL_FILE).write_text("1")
    with pytest.raises(JobCancelled):
        run_recipe(r, ctx)
    assert ctx.stations == {}


def test_cancel_done_job_rejected(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    assert client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/cancel").status_code == 409


def test_resume_with_other_voice(client, db):
    jid, job_dir = new_job(client)
    finish(db, job_dir, failed_at="tts")
    r = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/resume", json={"voice": "vieneu:Thùy Dung"})
    assert r.status_code == 200, r.text
    assert JobContext.load(job_dir).inputs["voice"] == "vieneu:Thùy Dung"
    bad = client.a.post(f"/api/app/w/{client.a.wid}/jobs/{jid}/resume", json={"voice": f"rieng:{uuid.uuid4()}"})
    assert bad.status_code == 422


def test_done_job_emails_creator_once(client, db, monkeypatch):
    sent = []
    from app.xvai.saas import mailer

    monkeypatch.setattr(mailer, "send_quietly", lambda to, subject, body: sent.append((to, subject, body)))
    jid, job_dir = new_job(client)
    finish(db, job_dir)
    jobs_sync.sync_job(db, job_dir)
    assert len(sent) == 1
    to, subject, body = sent[0]
    assert to == "a@vidu.vn" and "xong" in subject and f"/jobs/{jid}" in body

