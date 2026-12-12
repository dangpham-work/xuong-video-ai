"""Trạm `review` (T6.1): dừng job sau khi viết và soát kịch bản, chờ khách duyệt trên web.

Chưa duyệt: ghi `ctx.data["review"]["waiting"] = True` rồi báo `StationPaused`.
Khách duyệt (`approved = True`, do route web ghi) thì lần chạy sau đi tiếp tới trạm `tts`.
"""

from __future__ import annotations

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationPaused, StationResult, station

WAITING_NOTE = "Chờ bạn duyệt kịch bản"


def run_review(ctx: JobContext, params: dict) -> StationResult:
    state = ctx.data.setdefault("review", {})
    if state.get("approved"):
        state["waiting"] = False
        return StationResult(notes=["Đã duyệt kịch bản"])
    state["waiting"] = True
    raise StationPaused(WAITING_NOTE)


station("review")(run_review)
