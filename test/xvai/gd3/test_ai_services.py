"""T3.1: client dịch vụ AI cắm ngoài và sổ chi phí."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.xvai import ai_services, cost
from app.xvai.pipeline.context import JobContext


class _Handler(BaseHTTPRequestHandler):
    calls: list = []
    status = 200

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        type(self).calls.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        self.send_response(type(self).status)
        self.send_header("X-Cost-USD", "0.012")
        self.send_header("X-GPU-Seconds", "3.5")
        self.end_headers()
        self.wfile.write(b"KET-QUA")

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    _Handler.calls, _Handler.status = [], 200
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_service_without_url_is_unavailable(monkeypatch):
    monkeypatch.delenv("XVAI_SVC_CUTOUT_URL", raising=False)
    assert ai_services.service_url("cutout") is None
    with pytest.raises(ai_services.ServiceUnavailable):
        ai_services.call("cutout", __file__, "/tmp/khong-dung")


def test_unknown_service_rejected():
    with pytest.raises(ValueError):
        ai_services.service_url("xoa_watermark")


def test_call_posts_file_params_and_token(tmp_path, server, monkeypatch):
    monkeypatch.setenv("XVAI_SVC_CUTOUT_URL", server + "/cutout")
    monkeypatch.setenv("XVAI_AI_TOKEN", "bi-mat")
    src = tmp_path / "a.png"
    src.write_bytes(b"ANH")
    out = tmp_path / "out.png"
    res = ai_services.call("cutout", src, out, params={"x": 1})
    assert out.read_bytes() == b"KET-QUA"
    assert res.cost_usd == pytest.approx(0.012) and res.gpu_seconds == pytest.approx(3.5)
    call = _Handler.calls[0]
    assert call["path"] == "/cutout" and call["auth"] == "Bearer bi-mat"
    assert b"ANH" in call["body"] and b'{"x": 1}' in call["body"]


def test_http_error_raises_unavailable(tmp_path, server, monkeypatch):
    monkeypatch.setenv("XVAI_SVC_CUTOUT_URL", server)
    _Handler.status = 500
    src = tmp_path / "a.png"
    src.write_bytes(b"ANH")
    with pytest.raises(ai_services.ServiceUnavailable):
        ai_services.call("cutout", src, tmp_path / "o.png")
    assert not (tmp_path / "o.png").exists()


def test_cost_ledger_sums_items(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    cost.record(ctx, "studio", "cutout", usd=0.01, gpu_seconds=2)
    cost.record(ctx, "script", "llm", usd=0.002)
    total = ctx.data["cost"]
    assert len(total["items"]) == 2
    assert total["usd"] == pytest.approx(0.012) and total["gpu_seconds"] == pytest.approx(2)
    assert json.loads((ctx.job_dir / "job.json").read_text())["data"]["cost"]["usd"] == pytest.approx(0.012)


def test_cost_gpu_seconds_priced_from_yaml(tmp_path):
    ctx = JobContext.create(tmp_path, {})
    rate = cost.load_prices()["gpu_usd_per_hour"]
    cost.record(ctx, "lipsync", "lipsync", gpu_seconds=3600)
    assert ctx.data["cost"]["usd"] == pytest.approx(rate)
