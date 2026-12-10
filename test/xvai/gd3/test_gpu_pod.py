"""T3.7: tự bật/tắt pod GPU, API RunPod giả."""

import fcntl
import os
import time

import pytest

from app.xvai import ai_services, gpu_pod


@pytest.fixture
def pod(tmp_path, monkeypatch):
    state = {"status": "EXITED", "alive": False, "actions": []}

    def request(method, path="", body=None):
        if body:
            state["actions"].append(body["action"])
            state["status"] = "RUNNING" if body["action"] == "start" else "EXITED"
            state["alive"] = state["status"] == "RUNNING"
        return {"status": state["status"]}

    monkeypatch.setenv("RUNPOD_API_KEY", "gia")
    monkeypatch.setenv("XVAI_RUNPOD_POD_ID", "pod123")
    monkeypatch.setattr(gpu_pod, "_request", request)
    monkeypatch.setattr(gpu_pod, "_alive", lambda url: state["alive"])
    monkeypatch.setattr(gpu_pod, "_lock_path", lambda: tmp_path / "gpu.lock")
    monkeypatch.setattr(gpu_pod.time, "sleep", lambda s: None)
    return state


def test_does_nothing_without_config(tmp_path, monkeypatch):
    monkeypatch.delenv("RUNPOD_API_KEY", raising=False)
    monkeypatch.setattr(gpu_pod, "_request", lambda *a: pytest.fail("không được gọi RunPod"))
    with gpu_pod.using_pod("http://x"):
        pass
    assert gpu_pod.stop_if_idle() is False


def test_starts_when_off_and_stops_once_when_idle(pod):
    with gpu_pod.using_pod("http://x"):
        assert pod["actions"] == ["start"]
    with gpu_pod.using_pod("http://x"):
        pass
    assert pod["actions"] == ["start"]  # đang bật thì không gọi lại
    assert gpu_pod.stop_if_idle() is False  # vừa dùng xong
    later = time.time() + 11 * 60
    assert gpu_pod.stop_if_idle(later) is True
    assert gpu_pod.stop_if_idle(later) is False
    assert pod["actions"] == ["start", "stop"]


def test_never_stops_while_another_worker_uses_gpu(pod):
    with gpu_pod.using_pod("http://x"):
        os.utime(gpu_pod._lock_path(), (1, 1))  # lần gọi rất lâu
        assert gpu_pod.stop_if_idle() is False
        with open(gpu_pod._lock_path()) as fh, pytest.raises(BlockingIOError):
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert pod["actions"] == ["start"]


def test_pod_failure_becomes_service_unavailable(pod, tmp_path, monkeypatch):
    def fail(*a):
        raise gpu_pod.PodError("RunPod trả mã 400")

    monkeypatch.setattr(gpu_pod, "_request", fail)
    monkeypatch.setenv("XVAI_SVC_CUTOUT_URL", "http://127.0.0.1:9/cutout")
    with pytest.raises(ai_services.ServiceUnavailable, match="RunPod"):
        ai_services.call("cutout", __file__, tmp_path / "o")
