"""Trạm `render`: dựng từng Timeline của trạm lập kế hoạch thành output/v<k>.mp4."""

from __future__ import annotations

from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, load_timeline
from app.xvai.render.runner import RenderError, render_timeline

PLAN_STATIONS = ("plan_sales", "plan_talking", "plan_clips", "plan_avatar", "plan_localize")


def _timelines(ctx: JobContext) -> list[str]:
    for name in PLAN_STATIONS:
        block = ctx.data.get(name)
        if block and block.get("timelines"):
            return block["timelines"]
    raise StationError("Chưa có Timeline (trạm lập kế hoạch phải chạy trước)")


def run_render(ctx: JobContext, params: dict) -> StationResult:
    encoder = params.get("encoder") or None  # None: pick_encoder đọc cấu hình codec sẵn có
    log = logger.bind(job_id=ctx.job_id, station="render")
    videos, notes = [], []
    for k, rel in enumerate(_timelines(ctx), 1):
        try:
            t = load_timeline(ctx.resolve(rel))
            k = int(t.metadata.get("variant", k))
            res = render_timeline(t, ctx.job_dir, ctx.job_dir / "output" / f"v{k}.mp4", encoder=encoder)
        except (RenderError, TimelineError, OSError) as err:
            log.error("dựng phiên bản {} lỗi: {}", k, err)
            notes.append(f"Dựng phiên bản {k} lỗi: {str(err).splitlines()[0][:200]}")
            continue
        videos.append({"variant": k, "path": ctx.relpath(res.video), "seconds": res.seconds,
                       "encoder": res.encoder})
    if not videos:
        raise StationError("Không dựng được phiên bản nào. " + " ".join(notes))
    ctx.data["render"] = {"videos": videos}
    return StationResult(notes=notes)


station("render")(run_render)
