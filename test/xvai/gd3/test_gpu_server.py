"""T3.9: máy chủ GPU thật (uvicorn) với model giả, gọi bằng đúng client của đường ống."""

import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import requests
import uvicorn

from app.xvai import ai_services, gpu_pod

GPU_DIR = Path(__file__).resolve().parents[3] / "gpu_server"


@pytest.fixture
def gpu(monkeypatch):
    monkeypatch.syspath_prepend(str(GPU_DIR))
    monkeypatch.setenv("XVAI_AI_TOKEN", "khoa-thu")
    monkeypatch.setattr(ai_services, "POLL_SECONDS", 0.05)
    for name in ("server", "backends"):
        sys.modules.pop(name, None)
    import backends
    import server

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(server.app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    while not srv.started:
        time.sleep(0.02)
    server.base = f"http://127.0.0.1:{port}"
    for name in ai_services.SERVICES:
        monkeypatch.setenv(f"XVAI_SVC_{name.upper()}_URL", f"{server.base}/{name}")
    yield server, backends
    srv.should_exit = True
    thread.join(5)
    for name in ("server", "backends"):
        sys.modules.pop(name, None)


def test_slow_job_is_polled_until_done(gpu, tmp_path, monkeypatch):
    server, backends = gpu
    seen = {}

    def slow(inputs, params, work):
        time.sleep(0.4)
        seen.update(names=[p.name for p in inputs], params=params)
        (work / "ra.mp4").write_bytes(b"VIDEO")
        return work / "ra.mp4"

    monkeypatch.setitem(backends.BACKENDS, "lipsync", slow)
    face, voice = tmp_path / "mặt; rm -rf.png", tmp_path / "v.wav"
    face.write_bytes(b"a")
    voice.write_bytes(b"b")
    res = ai_services.call("lipsync", face, tmp_path / "out.mp4", {"variant": 1}, src2=voice)
    assert res.path.read_bytes() == b"VIDEO" and res.gpu_seconds >= 0.3
    assert seen == {"names": ["vao.png", "tieng.wav"], "params": {"variant": 1}}  # không dùng tên file của khách


def test_model_error_becomes_fallback_without_leaking(gpu, tmp_path, monkeypatch):
    def boom(*a):
        raise RuntimeError("/workspace/bi-mat")

    monkeypatch.setitem(gpu[1].BACKENDS, "cutout", boom)
    src = tmp_path / "a.png"
    src.write_bytes(b"x")
    with pytest.raises(ai_services.ServiceUnavailable) as err:
        ai_services.call("cutout", src, tmp_path / "o.png")
    assert "workspace" not in str(err.value) and not list(tmp_path.glob("*.part"))


def test_timeout_is_reported(gpu, tmp_path, monkeypatch):
    monkeypatch.setitem(gpu[1].BACKENDS, "cutout", lambda *a: time.sleep(1.5))
    monkeypatch.setattr(ai_services, "_conf", lambda name: {"timeout": 0.5})
    src = tmp_path / "a.png"
    src.write_bytes(b"x")
    with pytest.raises(ai_services.ServiceUnavailable, match="quá giờ"):
        ai_services.call("cutout", src, tmp_path / "o.png")


def test_rejects_bad_token_service_and_file(gpu, monkeypatch):
    server, _ = gpu
    url, ok = f"{server.base}/cutout", {"Authorization": "Bearer khoa-thu"}
    assert requests.post(url, files={"file": ("a.png", b"x")}, timeout=5).status_code == 401
    assert requests.get(url, params={"job": "x"}, timeout=5).status_code == 401
    assert requests.get(url, params={"job": "x"}, headers=ok, timeout=5).status_code == 404
    assert requests.post(f"{server.base}/xoa_logo", files={"file": ("a.png", b"x")}, headers=ok, timeout=5).status_code == 404
    assert requests.post(url, files={"file": ("a.sh", b"x")}, headers=ok, timeout=5).status_code == 415
    monkeypatch.setattr(server, "MAX_BYTES", 3)
    assert requests.post(url, files={"file": ("a.png", b"xxxxx")}, headers=ok, timeout=5).status_code == 413
    monkeypatch.delenv("XVAI_AI_TOKEN")
    assert requests.post(url, files={"file": ("a.png", b"x")}, headers=ok, timeout=5).status_code == 503


def test_customer_files_deleted_after_an_hour(gpu, tmp_path):
    server, _ = gpu
    work = tmp_path / "viec"
    work.mkdir()
    server.tasks["cu"] = server.Task(work, status="done", finished=time.time() - 3700)
    server._sweep()
    assert not work.exists() and "cu" not in server.tasks


def test_health_check_needs_our_header(gpu):
    server, _ = gpu
    assert gpu_pod._alive(f"{server.base}/cutout") is True  # 401 nhưng đúng máy chủ
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Proxy(BaseHTTPRequestHandler):  # pod tắt: proxy trả 404
        def do_GET(self):  # noqa: N802
            self.send_response(404)
            self.end_headers()

        def log_message(self, *a):
            pass

    other = HTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    assert gpu_pod._alive(f"http://127.0.0.1:{other.server_port}/cutout") is False
    other.shutdown()


def test_commands_match_upstream_and_hide_secrets(gpu, tmp_path, monkeypatch):
    _, backends = gpu
    runs = []

    def run(args, **kw):
        runs.append((args, kw))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(backends.subprocess, "run", run)
    monkeypatch.setattr(backends, "video_size", lambda p: (1080, 1920))
    video, voice = tmp_path / "vao.mp4", tmp_path / "tieng.wav"
    backends.desub([video], {}, tmp_path)
    args = runs[0][0]
    assert args[args.index("-c") + 1 :][:4] == ["1344", "1920", "0", "1080"]  # chỉ đáy khung
    assert args[args.index("--inpaint-mode") + 1] == "sttn-auto"
    out = backends.lipsync([video, voice], {}, tmp_path)
    assert out == tmp_path / "ket_qua" / "v15" / "ra.mp4"
    assert backends.separate([voice], {}, tmp_path).name == "no_vocals.wav"
    assert all("XVAI_AI_TOKEN" not in kw["env"] for _, kw in runs)
