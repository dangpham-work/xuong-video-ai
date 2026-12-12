"""Giao diện trạm và sổ đăng ký trạm.

Một trạm là hàm `run(ctx, params) -> StationResult`. Trạm ghi kết quả vào
`ctx.data[<tên trạm>]`; bộ chạy công thức lo ghi `job.json`. Lỗi trạm tự lùi
được thì không ném; lỗi không lùi được thì ném `StationError` với thông báo
tiếng Việt cho người dùng.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from app.xvai.pipeline.context import JobContext

_NAME = re.compile(r"^[a-z0-9_]+$")


@dataclass
class StationResult:
    fallback: str | None = None
    notes: list[str] = field(default_factory=list)


class StationError(Exception):
    def __init__(self, message_vi: str):
        super().__init__(message_vi)
        self.message_vi = message_vi


class StationPaused(Exception):
    """Trạm cần người làm tiếp (vd. duyệt kịch bản): bộ chạy dừng, không tính là lỗi.

    Trạm tự ghi vào `ctx.data` điều nó chờ; lần chạy sau gọi lại đúng trạm này."""

    def __init__(self, message_vi: str):
        super().__init__(message_vi)
        self.message_vi = message_vi


StationFunc = Callable[[JobContext, dict], StationResult]

_REGISTRY: dict[str, StationFunc] = {}


def station(name: str) -> Callable[[StationFunc], StationFunc]:
    if not _NAME.match(name):
        raise ValueError(f"Tên trạm chỉ gồm a-z, 0-9, _: {name!r}")

    def register(func: StationFunc) -> StationFunc:
        if name in _REGISTRY:
            raise ValueError(f"Trạm {name!r} đã được đăng ký")
        _REGISTRY[name] = func
        return func

    return register


def get_station(name: str) -> StationFunc:
    try:
        return _REGISTRY[name]
    except KeyError:
        known = ", ".join(sorted(_REGISTRY)) or "(chưa có)"
        raise KeyError(f"Không có trạm {name!r}. Trạm có sẵn: {known}") from None


def registered_stations() -> list[str]:
    return sorted(_REGISTRY)


def load_builtin_stations() -> None:
    """Import mọi module trong `app.xvai.stations` để các trạm tự đăng ký."""
    import pkgutil

    package = importlib.import_module("app.xvai.stations")
    for info in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package.__name__}.{info.name}")
