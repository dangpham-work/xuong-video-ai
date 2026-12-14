"""Trạm giả cho test bộ chạy công thức."""

import pytest

from app.xvai.pipeline import station as station_mod
from app.xvai.pipeline.station import StationError, StationResult

CALLS: dict[str, int] = {}


@pytest.fixture(autouse=True)
def fake_stations(monkeypatch):
    # Nạp trạm thật vào sổ gốc trước khi sao chép: nếu module trạm được import lần đầu trong lúc sổ đang là
    # bản sao tạm, trạm chỉ đăng ký vào bản sao và mất khỏi sổ gốc cho các test chạy sau.
    station_mod.load_builtin_stations()
    registry = dict(station_mod._REGISTRY)
    monkeypatch.setattr(station_mod, "_REGISTRY", registry)
    CALLS.clear()

    def echo(ctx, params):
        CALLS["echo"] = CALLS.get("echo", 0) + 1
        ctx.data["echo"] = {"text": params["text"], "n": params.get("n")}
        return StationResult(notes=["đã nhắc lại"])

    def upper(ctx, params):
        CALLS["upper"] = CALLS.get("upper", 0) + 1
        ctx.data["upper"] = {"text": params["text"].upper()}
        return StationResult(fallback="thu_cong")

    def boom(ctx, params):
        CALLS["boom"] = CALLS.get("boom", 0) + 1
        if not ctx.inputs.get("fixed"):
            raise StationError("Trạm thử bị lỗi")
        ctx.data["boom"] = {"ok": True}
        return StationResult()

    def crash(ctx, params):
        raise RuntimeError("bí mật nội bộ")

    registry.update(echo=echo, upper=upper, boom=boom, crash=crash)
    yield CALLS
