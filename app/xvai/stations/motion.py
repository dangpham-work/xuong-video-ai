"""Trạm `motion` (M11): biến ảnh sản phẩm thành cảnh chuyển động khoảng 5 giây.

Gọi dịch vụ `motion` (Wan2.2 hoặc cổng fal.ai). Không có dịch vụ, gọi lỗi hay kết quả
hỏng thì giữ ảnh; bộ dựng zoom chậm (Ken Burns) nên vẫn ra video hoàn chỉnh.
"""

from __future__ import annotations

from loguru import logger

from app.xvai import ai_services, cost
from app.xvai.ai_flags import force_ai_label
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.render.probe import ProbeError, probe_streams
from app.xvai.stations import ingest
from app.xvai.vi_text import to_nfc


def run_motion(ctx: JobContext, params: dict) -> StationResult:
    limit = int(params.get("max_scenes", 3))
    prompt = to_nfc(str(params.get("prompt") or "")).strip()
    conf = ingest.load_config()
    work = ctx.temp_dir("motion")
    out, notes, made = [], [], 0
    available = True
    for i, item in enumerate(current_media(ctx)):
        if item["kind"] != "image" or not available or made >= limit:
            out.append(item)
            continue
        raw, dst = work / f"raw_{i:02d}.mp4", work / f"motion_{i:02d}.mp4"
        try:
            res = ai_services.call("motion", ctx.resolve(item["path"]), raw,
                                   {"prompt": prompt, "seconds": 5, "width": 1080, "height": 1920})
            cost.record(ctx, "motion", "motion", res.cost_usd, res.gpu_seconds)
            ingest.normalize_video(raw, dst, conf["target_fps"], conf["normalize_timeout"])
            info = probe_streams(dst)
        except (ai_services.ServiceUnavailable, StationError, ProbeError) as err:
            available = False
            notes.append(f"Không tạo được cảnh chuyển động AI ({str(err)[:150]}), dùng hiệu ứng zoom trên ảnh")
            out.append(item)
            continue
        made += 1
        out.append(item | {"path": ctx.relpath(dst), "kind": "video", "duration": round(info["duration"], 3),
                           "width": info["width"], "height": info["height"], "fps": round(info["fps"], 3),
                           "has_audio": False})
    if made:
        force_ai_label(ctx, "Cảnh chuyển động do AI tạo")
    ctx.data["motion"] = {"media": out, "made": made}
    logger.bind(job_id=ctx.job_id, station="motion").info("{} cảnh AI", made)
    return StationResult(fallback=None if available else "ken_burns", notes=notes)


station("motion")(run_motion)
