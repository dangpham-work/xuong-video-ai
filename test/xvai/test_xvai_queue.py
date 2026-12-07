"""T2.8: hàng đợi job của Xưởng trên Redis và worker tách tiến trình."""

import os
import uuid

import pytest

from app.xvai import api as xvai_api
from app.xvai import queue as xq
from app.xvai import worker

pytestmark = pytest.mark.skipif(not os.getenv("MPT_TEST_REDIS_HOST"), reason="MPT_TEST_REDIS_HOST not set")


@pytest.fixture
def q():
    import redis

    client = redis.Redis(host=os.environ["MPT_TEST_REDIS_HOST"], port=int(os.getenv("MPT_TEST_REDIS_PORT", "6379")),
                         db=int(os.getenv("MPT_TEST_REDIS_DB", "15")), decode_responses=True)
    name = f"xvai:test:{uuid.uuid4().hex[:8]}"
    yield xq.JobQueue(client, name=name)
    client.delete(name, f"{name}:processing")


def test_push_pop_ack(q, tmp_path):
    q.push(tmp_path / "a")
    item = q.pop(timeout=1)
    assert item == str(tmp_path / "a")
    assert q.processing() == [item]
    q.ack(item)
    assert q.processing() == [] and q.pop(timeout=1) is None


def test_fifo(q, tmp_path):
    for n in ("a", "b", "c"):
        q.push(tmp_path / n)
    assert [q.pop(timeout=1) for _ in range(3)] == [str(tmp_path / n) for n in ("a", "b", "c")]


def test_worker_restart_keeps_queued_job(q, tmp_path):
    """Worker chết khi đang chạy job: lần khởi động sau đưa job về hàng đợi."""
    q.push(tmp_path / "a")
    q.pop(timeout=1)  # worker cũ lấy rồi chết, chưa ack
    assert q.recover() == 1
    assert q.pop(timeout=1) == str(tmp_path / "a")


def test_worker_runs_job_and_acks(q, tmp_path, monkeypatch):
    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path)
    ran = []
    monkeypatch.setattr(worker, "run_xvai_job", lambda job_dir: ran.append(job_dir))
    job = tmp_path / "ws" / "job1"
    job.mkdir(parents=True)
    q.push(job)
    assert worker.run_once(q, timeout=1) is True
    assert ran == [str(job)] and q.processing() == []


def test_worker_rejects_path_outside_jobs_root(q, tmp_path, monkeypatch):
    monkeypatch.setattr(xvai_api, "JOBS_ROOT", tmp_path / "jobs")
    ran = []
    monkeypatch.setattr(worker, "run_xvai_job", lambda job_dir: ran.append(job_dir))
    q.push(tmp_path / "jobs" / ".." / "etc")
    assert worker.run_once(q, timeout=1) is True
    assert ran == [] and q.processing() == []


def test_schedule_external_pushes_to_queue(q, tmp_path, monkeypatch):
    monkeypatch.setenv("XVAI_WORKER", "external")
    monkeypatch.setattr(xq, "default_queue", lambda: q)
    xvai_api._schedule(tmp_path / "job")
    assert q.pop(timeout=1) == str(tmp_path / "job")
