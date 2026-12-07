import json
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.xvai import api as xvai_api
from app.xvai.pipeline.context import JobContext


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    started = []
    monkeypatch.setattr(xvai_api, "_schedule", lambda job_dir: started.append(job_dir))
    app = FastAPI()
    app.include_router(xvai_api.router)
    app.dependency_overrides[xvai_api.verify_token] = lambda: None
    c = TestClient(app)
    c.started = started
    return c


def test_api_list_and_get_recipe(client):
    r = client.get("/api/v1/xvai/recipes")
    assert r.status_code == 200
    ids = [x["id"] for x in r.json()["recipes"]]
    assert "ban_hang_tu_clip" in ids
    item = next(x for x in r.json()["recipes"] if x["id"] == "ban_hang_tu_clip")
    assert item["title"] and item["description"]
    full = client.get("/api/v1/xvai/recipes/ban_hang_tu_clip").json()
    assert full["steps"][0]["use"] == "ingest" and any(i["key"] == "clips" for i in full["inputs"])
    assert client.get("/api/v1/xvai/recipes/khong_co").status_code == 404
    assert client.get("/api/v1/xvai/recipes/..%2Fx").status_code in (404, 422)


def _post(client, inputs, files=()):
    return client.post("/api/v1/xvai/jobs",
                       data={"recipe_id": "ban_hang_tu_clip", "inputs": json.dumps(inputs, ensure_ascii=False)},
                       files=[("clips", (name, data, "video/mp4")) for name, data in files])


def test_api_create_job_validates_inputs(client):
    r = _post(client, {"highlights": "mát", "variants": 9})
    assert r.status_code == 422
    errors = r.json()["errors"]
    assert "Tên sản phẩm" in json.dumps(errors, ensure_ascii=False)
    assert client.started == []


def test_api_create_job_saves_uploads_and_schedules(client, tmp_path):
    r = _post(client, {"product_name": "Áo", "highlights": "mát"}, files=[("../../a b.mp4", b"\x00" * 10)])
    assert r.status_code == 200
    job_id = r.json()["job_id"]
    uuid.UUID(job_id)
    job_dir = tmp_path / "jobs" / job_id
    assert client.started == [job_dir]
    ctx = JobContext.load(job_dir)
    [path] = ctx.inputs["clips"]
    assert path == "uploads/up_01.mp4"  # tương đối với job (mục 3.1)
    assert ctx.resolve(path).read_bytes() == b"\x00" * 10


def test_api_bad_inputs_json(client):
    r = client.post("/api/v1/xvai/jobs", data={"recipe_id": "ban_hang_tu_clip", "inputs": "{khong"})
    assert r.status_code == 422


def test_api_job_id_must_be_uuid(client):
    for bad in ("abc", "..", "1234"):
        assert client.get(f"/api/v1/xvai/jobs/{bad}").status_code in (404, 422)
    assert client.get(f"/api/v1/xvai/jobs/{uuid.uuid4()}").status_code == 404


def test_api_get_job_hides_absolute_paths(client, tmp_path):
    r = _post(client, {"product_name": "Áo", "highlights": "mát"}, files=[("a.mp4", b"\x00")])
    job_id = r.json()["job_id"]
    body = client.get(f"/api/v1/xvai/jobs/{job_id}")
    assert body.status_code == 200 and body.json()["job_id"] == job_id
    assert str(tmp_path) not in body.text and "uploads/" in body.text


def test_api_resume(client, tmp_path):
    job_id = _post(client, {"product_name": "Áo", "highlights": "mát"}, files=[("a.mp4", b"\x00")]).json()["job_id"]
    r = client.post(f"/api/v1/xvai/jobs/{job_id}/resume")
    assert r.status_code == 200 and client.started[-1] == tmp_path / "jobs" / job_id


def test_api_file_download_blocks_traversal(client, tmp_path):
    job_id = _post(client, {"product_name": "Áo", "highlights": "mát"}, files=[("a.mp4", b"\x00")]).json()["job_id"]
    out = tmp_path / "jobs" / job_id / "output"
    (out / "v1.mp4").write_bytes(b"video")
    ok = client.get(f"/api/v1/xvai/jobs/{job_id}/files/v1.mp4")
    assert ok.status_code == 200 and ok.content == b"video"
    for bad in ("../job.json", "..%2Fjob.json", "%2E%2E%2Fjob.json", "khong_co.mp4"):
        assert client.get(f"/api/v1/xvai/jobs/{job_id}/files/{bad}").status_code == 404, bad


def test_router_registered_in_app():
    from app.router import root_api_router
    assert any(getattr(r, "path", "").startswith("/api/v1/xvai/") for r in root_api_router.routes)


def test_api_rejects_server_paths_in_inputs(client, tmp_path):
    for with_upload in (False, True):
        r = _post(client, {"product_name": "Áo", "highlights": "mát", "clips": ["/etc/hostname"]},
                  files=[("a.mp4", b"\x00")] if with_upload else [])
        assert r.status_code == 422 and "clips" in r.json()["errors"]
    assert client.started == []
    assert not (tmp_path / "jobs").exists() or not any((tmp_path / "jobs").iterdir())


def test_api_resume_busy_job_returns_409(client, tmp_path):
    from app.xvai.pipeline.context import job_lock
    ctx = JobContext.create(tmp_path / "jobs", {}, recipe_id="ban_hang_tu_clip")
    with job_lock(ctx.job_dir):
        r = client.post(f"/api/v1/xvai/jobs/{ctx.job_id}/resume")
    assert r.status_code == 409 and client.started == []
    assert client.post(f"/api/v1/xvai/jobs/{ctx.job_id}/resume").status_code == 200
