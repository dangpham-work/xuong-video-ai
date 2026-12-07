"""T2.8: tiến độ từng trạm qua Server-Sent Events."""

import json
import threading
import time

from app.xvai.pipeline.context import JobContext, StationState
from app.xvai.saas import routes_events


def _job(shops):
    r = shops.a.post(f"/api/app/w/{shops.a.wid}/jobs",
                     data={"recipe_id": "ban_hang_tu_clip",
                           "inputs": json.dumps({"product_name": "Áo", "highlights": "mát"})},
                     files=[("clips", ("c.mp4", b"\x00", "video/mp4"))])
    return r.json()["job_id"]


def _events(resp) -> list[dict]:
    return [json.loads(line[5:]) for line in resp.text.splitlines() if line.startswith("data:")]


def _set(job_dir, name, status):
    ctx = JobContext.load(job_dir)
    ctx.stations[name] = StationState(status=status)
    ctx.save()


def _all_done(job_dir):
    from app.xvai.saas.jobs_sync import expected_steps

    ctx = JobContext.load(job_dir)
    for name in expected_steps(ctx):
        ctx.stations[name] = StationState(status="done")
    ctx.save()


def test_partial_stations_are_not_done(shops):
    from app.xvai.saas.jobs_sync import outcome_of

    job_dir = shops.jobs_root / shops.a.wid / _job(shops)
    _set(job_dir, "ingest", "done")
    assert outcome_of(JobContext.load(job_dir)) is None
    _all_done(job_dir)
    assert outcome_of(JobContext.load(job_dir)) == "done"


def test_sse_closes_when_done(shops, monkeypatch):
    monkeypatch.setattr(routes_events, "POLL_SECONDS", 0.05)
    job = _job(shops)
    _all_done(shops.jobs_root / shops.a.wid / job)
    r = shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/events")
    assert r.headers["content-type"].startswith("text/event-stream")
    events = _events(r)
    assert events[-1]["outcome"] == "done" and events[-1]["stations"]["export"]["status"] == "done"


def test_sse_emits_on_station_change(shops, monkeypatch):
    monkeypatch.setattr(routes_events, "POLL_SECONDS", 0.05)
    job = _job(shops)
    job_dir = shops.jobs_root / shops.a.wid / job
    _set(job_dir, "ingest", "running")

    def later():
        time.sleep(0.3)
        _set(job_dir, "ingest", "done")
        time.sleep(0.3)
        _set(job_dir, "script", "failed")

    threading.Thread(target=later).start()
    events = _events(shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/events"))
    assert [e["stations"]["ingest"]["status"] for e in events][:2] == ["running", "done"]
    assert events[-1]["outcome"] == "failed"


def test_sse_stops_after_max_seconds(shops, monkeypatch):
    monkeypatch.setattr(routes_events, "POLL_SECONDS", 0.05)
    monkeypatch.setattr(routes_events, "MAX_SECONDS", 0.3)
    job = _job(shops)
    events = _events(shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/events"))
    assert events and events[-1]["outcome"] is None


def test_sse_404_for_other_workspace(shops):
    job = _job(shops)
    assert shops.b.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/events").status_code == 404


def test_sse_not_compressed_by_proxies(shops, monkeypatch):
    """`no-transform`: proxy (Next rewrites, nginx) không được nén luồng SSE, vì nén thì dồn sự kiện tới cuối."""
    monkeypatch.setattr(routes_events, "POLL_SECONDS", 0.05)
    job = _job(shops)
    _all_done(shops.jobs_root / shops.a.wid / job)
    r = shops.a.get(f"/api/app/w/{shops.a.wid}/jobs/{job}/events")
    assert "no-transform" in r.headers["cache-control"]
