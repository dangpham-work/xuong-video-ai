"""Trạm `plan_clips` (M9): mỗi đoạn của `highlights` thành một Timeline 9:16.

Bên trong đoạn: bỏ khoảng lặng (dò bằng `silencedetect`, chỉ ghi mốc, không mã hóa
lại video dài), khung dọc bám mặt, zoom theo nhịp, phụ đề từ lời chép, tiêu đề
3 giây đầu. Giữ tiếng gốc.
"""

from __future__ import annotations

from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, dump_timeline, load_timeline
from app.xvai.source_plan import beat_clips, captions_for_ranges, crop_at
from app.xvai.stations import silence_cut
from app.xvai.stations.highlights import load_config

FPS = 30


def _speech(ctx: JobContext, src: str, duration: float) -> list[tuple[float, float]]:
    conf = silence_cut.load_config()
    silences = silence_cut.detect_silences(ctx.resolve(src), conf["threshold_db"], conf["min_silence"],
                                           max(int(conf["timeout"]), int(duration)))
    return silence_cut.snap_to_frames(silence_cut.keep_ranges(duration, silences, conf["margin"]), FPS)


def clip_ranges(keep: list[tuple[float, float]], a: float, b: float, min_piece: float = 0.3):
    out = [(max(a, x), min(b, y)) for x, y in keep if min(b, y) - max(a, x) >= min_piece]
    return out or [(a, b)]


def run_plan_clips(ctx: JobContext, params: dict) -> StationResult:
    chosen = (ctx.data.get("highlights") or {}).get("segments") or []
    if not chosen:
        raise StationError("Chưa chọn được đoạn nào (trạm highlights phải chạy trước)")
    cut = bool(params.get("cut_silence", True))
    punch = float(params.get("punch", 0.06))
    ai_label = bool(params.get("ai_label", False))
    media = {m["path"]: m for m in current_media(ctx)}
    headline_s = float(load_config()["headline_seconds"])
    speech: dict[str, list] = {}
    notes, paths, saved = [], [], 0.0
    out_dir = ctx.job_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    for k, seg in enumerate(chosen, 1):
        src, a, b = seg["src"], float(seg["start"]), float(seg["end"])
        item = media[src]
        ranges = [(a, b)]
        if cut and item.get("has_audio"):
            try:
                if src not in speech:
                    speech[src] = _speech(ctx, src, float(item["duration"]))
                ranges = clip_ranges(speech[src], a, b)
            except StationError as err:  # dò lặng lỗi: giữ nguyên đoạn
                notes.append(f"Đoạn {k}: không cắt được khoảng lặng ({err.message_vi[:120]})")
        clips: list[dict] = []
        for x, y in ranges:
            for clip in beat_clips(src, x, y, 0.5, 4.0, punch, start_index=len(clips)):
                clip["crop_x"] = crop_at(ctx, src, clip["in"], clip["out"])
                clips.append(clip)
        total = round(sum(c["out"] - c["in"] for c in clips), 3)
        saved += (b - a) - total
        texts = [{"text": seg["headline"], "start": 0.0, "end": round(min(headline_s, total), 3), "style": "hook"}]
        texts += [c | {"end": min(c["end"], total)} for c in captions_for_ranges(ctx, src, ranges)
                  if c["start"] < total - 0.01]
        if ai_label:
            from app.xvai.stations.plan_sales import ai_label_text

            texts.append({"text": ai_label_text(), "start": 0.0, "end": total, "style": "label"})
        data = {"version": 1, "canvas": {"width": 1080, "height": 1920, "fps": FPS}, "clips": clips,
                "audio": {"voice": None, "music": None, "source_volume": 1.0}, "texts": texts,
                "metadata": {"template": "cat_livestream", "variant": k, "hook": seg["headline"],
                             "source_range": [a, b], "score": seg["score"], "source": "plan_clips"}}
        try:
            timeline = load_timeline(data)
        except TimelineError as err:
            raise StationError(f"Lập Timeline clip {k} lỗi: {err}") from None
        path = out_dir / f"timeline_v{k}.json"
        dump_timeline(timeline, path)
        paths.append(ctx.relpath(path))
    report = [f"Clip {k}: {_clock(s['start'])} đến {_clock(s['end'])}, điểm {s['score']:.1f}, «{s['headline']}»"
              for k, s in enumerate(chosen, 1)]
    report.append(f"Đã cắt {saved:.1f} giây im lặng trong các clip".replace(".", ","))
    ctx.data["plan_clips"] = {"timelines": paths, "template": "cat_livestream", "report": report}
    logger.bind(job_id=ctx.job_id, station="plan_clips").info("{} clip", len(paths))
    return StationResult(notes=notes)


def _clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


station("plan_clips")(run_plan_clips)
