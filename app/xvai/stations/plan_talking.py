"""Trạm `plan_talking`: Timeline cho công thức `edit_noi_chuyen`.

Video nguồn đã qua `silence_cut`; trạm chia thành các nhịp ngắn, zoom xen kẽ
(punch-in), khung dọc bám mặt theo `reframe`, giữ tiếng gốc, thêm phụ đề từ lời
chép và tiêu đề 3 giây đầu nếu người dùng nhập.
"""

from __future__ import annotations

from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, dump_timeline, load_timeline
from app.xvai.source_plan import beat_clips, captions_for_ranges, crop_at
from app.xvai.vi_text import to_nfc


def run_plan_talking(ctx: JobContext, params: dict) -> StationResult:
    media = [m for m in current_media(ctx) if m.get("kind") == "video"]
    if not media:
        raise StationError("Cần một video quay nói chuyện (file video, không phải ảnh)")
    beat = float(params.get("beat", 3.5))
    punch = float(params.get("punch", 0.08)) if params.get("zoom", True) else 0.0
    title = to_nfc(str(params.get("title") or "")).strip()
    ai_label = bool(params.get("ai_label", False))
    notes: list[str] = []

    clips: list[dict] = []
    captions: list[dict] = []
    offset = 0.0
    for item in media:
        duration = float(item["duration"])
        for clip in beat_clips(item["path"], 0.0, duration, 0.5, beat, punch, start_index=len(clips)):
            clip["crop_x"] = crop_at(ctx, item["path"], clip["in"], clip["out"])
            clips.append(clip)
        for line in captions_for_ranges(ctx, item["path"], [(0.0, duration)]):
            captions.append(line | {"start": round(line["start"] + offset, 3), "end": round(line["end"] + offset, 3),
                                    "words": [w | {"start": round(w["start"] + offset, 3),
                                                   "end": round(w["end"] + offset, 3)} for w in line["words"]]})
        offset += duration
    total = round(offset, 3)

    texts = [c | {"end": min(c["end"], total)} for c in captions if c["start"] < total]
    if title:
        texts.insert(0, {"text": title, "start": 0.0, "end": min(3.0, total), "style": "hook"})
    if not captions:
        notes.append("Không có lời chép nên video không có phụ đề (cần model Whisper trên máy chủ)")
    if ai_label:
        from app.xvai.stations.plan_sales import ai_label_text

        texts.append({"text": ai_label_text(), "start": 0.0, "end": total, "style": "label"})

    saved = float((ctx.data.get("silence_cut") or {}).get("saved_seconds") or 0.0)
    data = {"version": 1, "canvas": {"width": 1080, "height": 1920, "fps": 30}, "clips": clips,
            "audio": {"voice": None, "music": None, "source_volume": 1.0},
            "texts": texts,
            "metadata": {"template": "edit_noi_chuyen", "variant": 1, "hook": title or None,
                         "saved_seconds": saved, "source": "plan_talking"}}
    try:
        timeline = load_timeline(data)
    except TimelineError as err:
        raise StationError(f"Lập Timeline lỗi: {err}") from None
    path = ctx.job_dir / "output" / "timeline_v1.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    dump_timeline(timeline, path)
    before = total + saved
    ctx.data["plan_talking"] = {
        "timelines": [ctx.relpath(path)], "template": "edit_noi_chuyen",
        "report": [f"Đã cắt {saved:.1f} giây im lặng".replace(".", ",") +
                   (f" ({saved / before * 100:.0f}% độ dài gốc)" if before > 0 else ""),
                   f"Số nhịp zoom: {sum(1 for c in clips if c['zoom'])}"],
    }
    logger.bind(job_id=ctx.job_id, station="plan_talking").info("{} nhịp, {} dòng phụ đề", len(clips), len(captions))
    return StationResult(fallback=None if captions else "khong_phu_de", notes=notes)


station("plan_talking")(run_plan_talking)
