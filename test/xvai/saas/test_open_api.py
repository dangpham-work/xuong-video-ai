"""T5.2: API đối tác /api/open/v1 (Kế hoạch 5, mục 4): endpoint, mã lỗi, nhật ký gọi."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.xvai.pipeline.context import JobContext
from app.xvai.saas import credit
from app.xvai.saas.models import ApiCallLog, CreditLedger, Job, Wallet, Workspace

INPUTS = {"product_name": "Áo thun", "highlights": "mát"}
P = "/api/open/v1"


@pytest.fixture
def api(shops, db):
    """Shop A có gói Bán chạy và một khóa API; `api.a` là TestClient đã gắn khóa."""
    from app.xvai.saas import api_keys, routes_api_keys, routes_open_api
    from app.xvai.saas.models import Membership

    shops.app.include_router(routes_open_api.router)
    shops.app.include_router(routes_api_keys.router)
    for c in (shops.a, shops.b):
        ws = db.get(Workspace, uuid.UUID(c.wid))
        ws.plan_id = "tron_goi_ban_chay"
        owner = db.scalar(select(Membership.user_id).where(Membership.workspace_id == ws.id))
        _, secret = api_keys.create(db, ws, owner, "Máy chủ")
        client = TestClient(shops.app)
        client.headers["Authorization"] = f"Bearer {secret}"
        client.wid, client.secret = c.wid, secret
        setattr(shops, "key_a" if c is shops.a else "key_b", client)
    db.flush()
    return shops


def post_job(c, inputs=INPUTS, **extra):
    return c.post(f"{P}/jobs", data={"recipe_id": "ban_hang_tu_clip",
                                     "inputs": json.dumps(inputs, ensure_ascii=False), **extra},
                  files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])


def err(r):
    return r.json()["error"]["code"]


# ---- xác thực và định dạng lỗi ----

def test_errors_use_the_documented_shape(api):
    bare = TestClient(api.app)
    r = bare.get(f"{P}/balance")
    assert r.status_code == 401 and r.json() == {"error": {"code": "missing_api_key", "message": r.json()["error"]["message"]}}
    r = bare.get(f"{P}/balance", headers={"X-API-Key": "xv_live_sai"})
    assert r.status_code == 401 and err(r) == "invalid_api_key"


def test_plan_checks(api, db):
    ws = db.get(Workspace, uuid.UUID(api.key_a.wid))
    ws.plan_expires_at = datetime.now(UTC) - timedelta(days=1)
    db.flush()
    assert err(api.key_a.get(f"{P}/balance")) == "plan_expired"
    ws.plan_expires_at = datetime.now(UTC) + timedelta(days=5)
    ws.plan_id = "tron_goi_khoi_dau"
    db.flush()
    r = api.key_a.get(f"{P}/balance")
    assert r.status_code == 403 and err(r) == "plan_not_allowed"


def test_web_routes_keep_their_old_error_shape(api):
    r = api.a.get(f"/api/app/w/{api.a.wid}/jobs/{uuid.uuid4()}")
    assert r.status_code == 404 and "detail" in r.json()


# ---- số dư, công thức ----

def test_balance(api):
    r = api.key_a.get(f"{P}/balance")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["balance"] == 1000 and body["plan_id"] == "tron_goi_ban_chay"
    assert body["concurrency"] == {"running": 3, "queued": 5} and body["plan_expires_at"]


def test_recipes_list_prices_and_hide_unsold(api, monkeypatch):
    monkeypatch.setenv("XVAI_HIDDEN_RECIPES", "avatar_ban_hang")
    rows = api.key_a.get(f"{P}/recipes").json()["recipes"]
    ids = [r["id"] for r in rows]
    assert "ban_hang_tu_clip" in ids and "avatar_ban_hang" not in ids
    clip = next(r for r in rows if r["id"] == "ban_hang_tu_clip")
    assert clip["credits"]["base"] > 0 and "per_extra_30s" in clip["credits"]
    assert api.key_a.get(f"{P}/recipes/ban_hang_tu_clip").json()["id"] == "ban_hang_tu_clip"
    r = api.key_a.get(f"{P}/recipes/avatar_ban_hang")
    assert r.status_code == 404 and err(r) == "recipe_not_found"


def test_estimate(api):
    r = api.key_a.post(f"{P}/jobs/estimate", json={"recipe_id": "ban_hang_tu_clip", "inputs": {"variants": 2}})
    assert r.status_code == 200 and r.json()["enough"] is True and r.json()["credits"] > 0
    r = api.key_a.post(f"{P}/jobs/estimate", json={"inputs": {}})
    assert r.status_code == 422 and err(r) == "invalid_input" and "recipe_id" in r.json()["error"]["fields"]


# ---- job ----

def test_create_job_then_read_it(api, db):
    r = post_job(api.key_a)
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["status"] == "queued"
    job = db.get(Job, uuid.UUID(body["job_id"]))
    assert job.workspace_id == uuid.UUID(api.key_a.wid) and job.credits_held == 15
    assert len(api.started) == 1
    got = api.key_a.get(f"{P}/jobs/{body['job_id']}").json()
    assert got["job_id"] == body["job_id"] and got["status"] == "queued" and got["recipe_id"] == "ban_hang_tu_clip"
    assert got["files"] == [] and isinstance(got["stations"], list)
    listed = api.key_a.get(f"{P}/jobs").json()
    assert [j["job_id"] for j in listed["jobs"]] == [body["job_id"]] and listed["next_cursor"] is None


def test_done_maps_to_succeeded_and_lists_files(api, db):
    job_id = post_job(api.key_a).json()["job_id"]
    job_dir = api.jobs_root / api.key_a.wid / job_id
    ctx = JobContext.load(job_dir)
    ctx.data["export"] = {"files": ["v1.mp4", "v1.jpg"]}
    ctx.save()
    (job_dir / "output" / "v1.mp4").write_bytes(b"mp4")
    db.get(Job, uuid.UUID(job_id)).status = "done"
    db.flush()
    got = api.key_a.get(f"{P}/jobs/{job_id}").json()
    assert got["status"] == "succeeded"
    assert got["files"] == [{"name": "v1.mp4", "url": f"{P}/jobs/{job_id}/files/v1.mp4"},
                            {"name": "v1.jpg", "url": f"{P}/jobs/{job_id}/files/v1.jpg"}]
    r = api.key_a.get(got["files"][0]["url"])
    assert r.status_code == 200 and r.content == b"mp4"
    assert api.key_a.get(f"{P}/jobs/{job_id}/files/..%2Fjob.json").status_code == 404


def test_job_input_errors(api):
    r = post_job(api.key_a, inputs={})
    assert r.status_code == 422 and err(r) == "invalid_input" and r.json()["error"]["fields"]
    r = api.key_a.post(f"{P}/jobs", data={"recipe_id": "khong_co"})
    assert r.status_code == 404 and err(r) == "recipe_not_found"


def test_insufficient_credits_creates_nothing(api, db):
    db.get(Wallet, uuid.UUID(api.key_a.wid)).balance = 3
    db.flush()
    r = post_job(api.key_a)
    assert r.status_code == 402 and err(r) == "insufficient_credits"
    assert db.scalar(select(func.count(Job.id))) == 0 and api.started == []


def test_other_shop_job_is_not_found(api):
    job_id = post_job(api.key_a).json()["job_id"]
    for path in (f"{P}/jobs/{job_id}", f"{P}/jobs/{job_id}/files/v1.mp4", f"{P}/jobs/khong-phai-uuid"):
        r = api.key_b.get(path)
        assert r.status_code == 404 and err(r) == "job_not_found", path
    assert api.key_b.get(f"{P}/jobs").json()["jobs"] == []


def test_cancel_failed_job_refunds(api, db):
    job_id = post_job(api.key_a).json()["job_id"]
    r = api.key_a.post(f"{P}/jobs/{job_id}/cancel")
    assert r.status_code == 409 and err(r) == "job_not_cancellable"
    db.get(Job, uuid.UUID(job_id)).status = "failed"
    db.flush()
    r = api.key_a.post(f"{P}/jobs/{job_id}/cancel")
    assert r.status_code == 200, r.text
    assert r.json()["balance"] == 1000
    kinds = db.scalars(select(CreditLedger.kind).where(CreditLedger.job_id == uuid.UUID(job_id))).all()
    assert "release" in kinds


def test_list_jobs_pages_with_cursor(api, db):
    owner = db.get(Job, uuid.UUID(post_job(api.key_a).json()["job_id"])).user_id
    base = datetime.now(UTC) - timedelta(days=1)
    for i in range(55):
        db.add(Job(workspace_id=uuid.UUID(api.key_a.wid), user_id=owner, recipe_id="ban_hang_tu_clip",
                   created_at=base - timedelta(minutes=i)))
    db.flush()
    first = api.key_a.get(f"{P}/jobs").json()
    assert len(first["jobs"]) == 50 and first["next_cursor"]
    second = api.key_a.get(f"{P}/jobs", params={"cursor": first["next_cursor"]}).json()
    assert len(second["jobs"]) == 6 and second["next_cursor"] is None
    assert not {j["job_id"] for j in first["jobs"]} & {j["job_id"] for j in second["jobs"]}
    r = api.key_a.get(f"{P}/jobs", params={"cursor": "rac"})
    assert r.status_code == 422 and err(r) == "invalid_input"


def test_openapi_only_has_open_routes(api):
    doc = api.key_a.get(f"{P}/openapi.json").json()
    assert doc["openapi"].startswith("3.")
    paths = set(doc["paths"])
    assert f"{P}/jobs" in paths and f"{P}/balance" in paths
    assert all(p.startswith(P) for p in paths)
    assert TestClient(api.app).get(f"{P}/openapi.json").status_code == 200  # tài liệu không cần khóa


# ---- nhật ký gọi ----

def test_calls_are_logged_without_secrets(api, db):
    api.key_a.get(f"{P}/balance")
    api.key_a.get(f"{P}/jobs/{uuid.uuid4()}")
    TestClient(api.app).get(f"{P}/balance")  # chưa xác thực: không biết shop nào, không ghi
    rows = db.scalars(select(ApiCallLog).order_by(ApiCallLog.id)).all()
    assert [(r.method, r.path, r.status) for r in rows] == [
        ("GET", "/balance", 200), ("GET", "/jobs/{job_id}", 404)]
    assert all(r.workspace_id == uuid.UUID(api.key_a.wid) and r.duration_ms >= 0 for r in rows)
    shown = api.a.get(f"/api/app/w/{api.a.wid}/api-keys").json()
    assert [c["status"] for c in shown["recent_calls"]] == [404, 200]
    assert shown["calls_this_month"] == 2


def test_cleanup_drops_old_call_logs(api, db, tmp_path):
    from app.xvai.saas import cleanup

    api.key_a.get(f"{P}/balance")
    db.add(ApiCallLog(workspace_id=uuid.UUID(api.key_a.wid), method="GET", path="/balance", status=200,
                      duration_ms=1, created_at=datetime.now(UTC) - timedelta(days=31)))
    db.flush()
    report = cleanup.run(db, tmp_path)
    assert report["api_calls_removed"] == 1
    assert db.scalar(select(func.count(ApiCallLog.id))) == 1


def test_web_job_route_still_works(api, db):
    """Route web gọi lại cùng job_service: vẫn trả {job_id} và giữ credit như trước."""
    from test.xvai.saas.test_credit_api import post_job as web_post

    r = web_post(api.a)
    assert r.status_code == 200 and set(r.json()) == {"job_id"}
    assert credit.balance_of(db, uuid.UUID(api.a.wid)) == 985
