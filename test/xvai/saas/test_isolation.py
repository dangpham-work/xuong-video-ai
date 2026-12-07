"""T2.3: workspace và cô lập dữ liệu giữa các shop (Kế hoạch 2, mục 3.3 và mục 5, dòng 4)."""

import json
import re
import uuid

from sqlalchemy import select

from app.xvai.saas.models import Job, Membership

INPUTS = {"product_name": "Áo thun", "highlights": "mát"}


def create_job(client, inputs=INPUTS, extra=None):
    data = {"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs, ensure_ascii=False), **(extra or {})}
    return client.post(f"/api/app/w/{client.wid}/jobs", data=data,
                       files=[("clips", ("clip.mp4", b"\x00" * 10, "video/mp4"))])


def _fill(path: str, wid: str, ids: dict) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: {"wid": wid, "name": "v1.mp4", "recipe_id": "ban_hang_tu_clip",
                                          **ids}[m.group(1)], path)


def _workspace_routes(app):
    for route in app.routes:
        if "{wid}" in route.path:
            for method in route.methods - {"HEAD"}:
                yield method, route.path


def test_isolation_matrix(shops):
    """B gọi mọi route có {wid} của app: dùng wid của A, hoặc wid của B với id (job, lệnh nạp) của A -> 404."""
    job_a = create_job(shops.a).json()["job_id"]
    topup_a = shops.a.post(f"/api/app/w/{shops.a.wid}/topups", json={"package_id": "goi_50k"}).json()["id"]
    ids = {"job_id": job_a, "topup_id": topup_a}
    (shops.jobs_root / shops.a.wid / job_a / "output").mkdir(parents=True, exist_ok=True)
    (shops.jobs_root / shops.a.wid / job_a / "output" / "v1.mp4").write_bytes(b"video-cua-a")
    routes = list(_workspace_routes(shops.app))
    assert len(routes) >= 12
    for method, path in routes:
        for wid in (shops.a.wid, shops.b.wid):
            if wid == shops.b.wid and not any(f"{{{k}}}" in path for k in ids):
                continue  # route của chính B không chứa id của A: không phải truy cập chéo
            r = shops.b.request(method, _fill(path, wid, ids))
            assert r.status_code == 404, (method, path, wid == shops.a.wid, r.status_code)
            assert b"video-cua-a" not in r.content


def test_not_logged_in_gets_401(shops):
    assert shops.new_client().get(f"/api/app/w/{shops.a.wid}/jobs").status_code == 401


def test_owner_can_read_own_job_and_file(shops):
    job = create_job(shops.a).json()["job_id"]
    assert shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}").status_code == 200
    out = shops.jobs_root / shops.a.wid / job / "output"
    out.mkdir(exist_ok=True)
    (out / "v1.mp4").write_bytes(b"ok")
    assert shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/files/v1.mp4").content == b"ok"


def test_b_lists_only_own_jobs(shops):
    create_job(shops.a)
    mine = create_job(shops.b).json()["job_id"]
    ids = [j["id"] for j in shops.b.get(f"/api/app/w/{shops.b.wid}/jobs").json()["jobs"]]
    assert ids == [mine]


def test_job_dir_is_under_workspace(shops, db):
    job = create_job(shops.a).json()["job_id"]
    assert (shops.jobs_root / shops.a.wid / job / "job.json").is_file()
    assert shops.started == [shops.jobs_root / shops.a.wid / job]
    row = db.get(Job, uuid.UUID(job))
    assert str(row.workspace_id) == shops.a.wid and row.status == "queued"


def test_workspace_id_in_body_is_ignored(shops, db):
    job = create_job(shops.b, extra={"workspace_id": shops.a.wid}).json()["job_id"]
    assert str(db.get(Job, uuid.UUID(job)).workspace_id) == shops.b.wid


def test_invalid_inputs_create_nothing(shops, db):
    r = create_job(shops.a, inputs={"highlights": "mát"})
    assert r.status_code == 422
    assert db.scalar(select(Job.id)) is None
    assert not (shops.jobs_root / shops.a.wid).exists() or not any((shops.jobs_root / shops.a.wid).iterdir())


def test_agency_member_of_two_workspaces_sees_both(shops, db):
    """Agency: một người dùng thuộc hai workspace thì thấy job của cả hai."""
    job_b = create_job(shops.b).json()["job_id"]
    user_a = db.scalar(select(Membership.user_id).where(Membership.workspace_id == uuid.UUID(shops.a.wid)))
    db.add(Membership(user_id=user_a, workspace_id=uuid.UUID(shops.b.wid), role="member"))
    db.flush()
    assert shops.a.get(f"/api/app/w/{shops.b.wid}/jobs/{job_b}").status_code == 200
    me = shops.a.get("/api/app/auth/me").json()
    assert {w["id"] for w in me["workspaces"]} == {shops.a.wid, shops.b.wid}


def test_create_workspace(shops):
    r = shops.a.post("/api/app/workspaces", json={"name": "Shop thứ hai"})
    assert r.status_code == 201
    assert len(shops.a.get("/api/app/workspaces").json()["workspaces"]) == 2


def test_bad_wid_is_404(shops):
    assert shops.a.get("/api/app/w/khong-phai-uuid/jobs").status_code == 404


def test_recipes_listed_for_member(shops):
    r = shops.a.get(f"/api/app/w/{shops.a.wid}/recipes")
    assert "ban_hang_tu_clip" in [x["id"] for x in r.json()["recipes"]]
