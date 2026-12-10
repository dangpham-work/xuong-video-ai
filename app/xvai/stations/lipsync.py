"""Trạm `portrait` và `lipsync` (M11): nhân vật nói theo giọng đọc.

`portrait` nhận một ảnh chân dung hoặc video mẫu của người đã đồng ý (ô xác nhận trong
công thức là bắt buộc). `lipsync` gọi dịch vụ nhép môi (MuseTalk hoặc LatentSync) cho
từng phiên bản giọng đọc. Không có dịch vụ: dùng ảnh hoặc video chân dung như cũ, giọng
đọc đè lên. Video công thức này luôn mang nhãn AI.
"""

from __future__ import annotations

from loguru import logger

from app.xvai import ai_services, cost
from app.xvai.ai_flags import force_ai_label
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.render.probe import ProbeError, probe_streams
from app.xvai.stations import ingest

PORTRAIT_INDEX = 90  # số thứ tự file, không trùng với các nguồn của trạm ingest


def run_portrait(ctx: JobContext, params: dict) -> StationResult:
    if params.get("consent") is not True:
        raise StationError("Cần xác nhận người trong ảnh hoặc video đã đồng ý cho tạo avatar")
    files = ingest._as_list(params.get("files"))
    if not files:
        raise StationError("Cần một ảnh chân dung hoặc video mẫu")
    rejected: list[dict] = []
    src = ingest._inside_job(ctx, files[0])
    item = ingest._accept_file(ctx, src, PORTRAIT_INDEX, ingest.load_config(), rejected) if src else None
    if item is None:
        reason = rejected[0]["reason_vi"] if rejected else "Đường dẫn không hợp lệ"
        raise StationError(f"Không dùng được ảnh hoặc video chân dung: {reason}")
    ctx.data["portrait"] = {"item": item}
    force_ai_label(ctx, "Nhân vật nói do AI tạo")
    notes = ["Chỉ dùng file chân dung đầu tiên"] if len(files) > 1 else []
    return StationResult(notes=notes)


def run_lipsync(ctx: JobContext, params: dict) -> StationResult:
    portrait = (ctx.data.get("portrait") or {}).get("item")
    variants = (ctx.data.get("tts") or {}).get("variants") or []
    if not portrait or not variants:
        raise StationError("Thiếu chân dung hoặc giọng đọc (trạm portrait và tts phải chạy trước)")
    conf = ingest.load_config()
    work = ctx.temp_dir("lipsync")
    out, notes, available = [], [], True
    for v in variants:
        k = v["variant"]
        item = None
        if available:
            raw, dst = work / f"raw_v{k}.mp4", work / f"avatar_v{k}.mp4"
            try:
                res = ai_services.call("lipsync", ctx.resolve(portrait["path"]), raw, {"variant": k},
                                       src2=ctx.resolve(v["voice"]))
                cost.record(ctx, "lipsync", "lipsync", res.cost_usd, res.gpu_seconds)
                ingest.normalize_video(raw, dst, conf["target_fps"], conf["normalize_timeout"])
                info = probe_streams(dst)
                item = portrait | {"path": ctx.relpath(dst), "kind": "video", "width": info["width"],
                                   "height": info["height"], "duration": round(info["duration"], 3),
                                   "fps": round(info["fps"], 3), "has_audio": info["has_audio"]}
            except (ai_services.ServiceUnavailable, StationError, ProbeError) as err:
                available = False
                notes.append(f"Không nhép môi được ({str(err)[:150]}), dùng chân dung không nhép môi")
        out.append({"variant": k, "synced": item is not None, "item": item or portrait})
    ctx.data["lipsync"] = {"variants": out}
    logger.bind(job_id=ctx.job_id, station="lipsync").info("{}/{} bản nhép môi", sum(x["synced"] for x in out), len(out))
    return StationResult(fallback=None if available else "anh_tinh", notes=notes)


station("portrait")(run_portrait)
station("lipsync")(run_lipsync)
