"""Trạm `plan_avatar` (M11): xen cảnh nhân vật nói với cảnh cận sản phẩm.

Hook và CTA luôn là nhân vật; các câu thân bài xen kẽ sản phẩm rồi nhân vật. Cảnh đã
nhép môi lấy đúng mốc của giọng đọc (`in` = thời điểm trong video) nên khẩu hình khớp;
vì vậy không dùng chuyển cảnh chồng và mọi mốc làm tròn theo khung hình.
"""

from __future__ import annotations

import random
import shutil
from pathlib import Path

from loguru import logger

from app.xvai.ai_flags import force_ai_label
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, dump_timeline, load_timeline
from app.xvai.source_plan import crop_for_face
from app.xvai.stations import plan_sales, reframe

FPS = 30
MAX_SHOT = 3.0


def _frame(t: float) -> float:
    return round(t * FPS) / FPS


def _avatar_clip(entry: dict, start: float, end: float, crop_x: float) -> dict:
    item, length = entry["item"], end - start
    at = 0.0
    if item["kind"] == "video":
        at = start if entry["synced"] else start % max(0.1, item["duration"] - length)
        if at + length > item["duration"] and not entry["synced"]:
            at = 0.0
    return {"src": item["path"], "in": round(at, 4), "out": round(at + length, 4), "fit": "cover",
            "crop_x": crop_x, "zoom": 0.04 if item["kind"] == "image" else 0.0, "transition": "none"}


def _product_clips(shots: list[dict], cursor: int, start: float, end: float) -> tuple[list[dict], int]:
    clips, t = [], start
    while end - t > 1e-6:
        shot = shots[cursor % len(shots)]
        cursor += 1
        room = MAX_SHOT if shot["kind"] == "image" else min(MAX_SHOT, shot["out"] - shot["in"])
        stop = min(end, _frame(t + max(room, 0.5)))
        if end - stop < 0.5:
            stop = end
        clips.append({"src": shot["src"], "in": round(shot["in"], 4), "out": round(shot["in"] + stop - t, 4),
                      "fit": "cover", "crop_x": shot.get("crop_x", 0.5), "zoom": 0.05, "transition": "none"})
        t = stop
    return clips, cursor


def run_plan_avatar(ctx: JobContext, params: dict) -> StationResult:
    tts, script = ctx.data.get("tts"), ctx.data.get("script")
    avatars = {v["variant"]: v for v in (ctx.data.get("lipsync") or {}).get("variants", [])}
    media = current_media(ctx)
    if not (tts and script and avatars and media):
        raise StationError("Thiếu kịch bản, giọng đọc, nhân vật hoặc ảnh sản phẩm")
    force_ai_label(ctx, "Nhân vật nói do AI tạo")
    portrait = ctx.data["portrait"]["item"]
    faces = reframe.detect_faces(str(ctx.resolve(portrait["path"])), 1.0, 5)
    crop_x = crop_for_face(faces[0][1], portrait["width"], portrait["height"]) if faces else 0.5
    shots = plan_sales._shots(ctx, media)
    captions = {v["variant"]: v["lines"] for v in (ctx.data.get("caption") or {}).get("variants", [])}
    songs = plan_sales._songs(plan_sales.music_dir(params))
    offset = random.Random(ctx.job_id).randrange(len(songs)) if songs else 0
    price = str(params.get("price") or "").strip()
    out_dir = ctx.job_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths, cursor = [], 0
    for v in tts["variants"]:
        k, line = v["variant"], v["timeline"]
        total = _frame(v["duration"] + plan_sales.TAIL)
        clips: list[dict] = []
        for n, part in enumerate(line):
            start = _frame(part["start"]) if n else 0.0
            end = _frame(line[n + 1]["start"]) if n + 1 < len(line) else total
            if end - start < 0.1:
                continue
            if part["id"].startswith("body_") and n % 2 == 1:
                more, cursor = _product_clips(shots, cursor, start, end)
                clips += more
            else:
                clips.append(_avatar_clip(avatars[k], start, end, crop_x))
        music = song = None
        if songs:
            song = songs[(offset + k - 1) % len(songs)]
            dst = ctx.temp_dir("plan_avatar") / f"nhac_v{k}{song.suffix.lower()}"
            shutil.copyfile(song, dst)
            music = ctx.relpath(dst)
        cta = line[-1]["start"]
        hook_end = line[0]["end"]
        texts = [{"text": script["hooks"][k - 1], "start": 0.0, "end": hook_end, "style": "hook"}]
        texts += [{"text": c["text"], "start": c["start"], "end": c["end"], "style": "caption",
                   "words": c.get("words")} for c in captions.get(k, []) if hook_end - 1e-3 <= c["start"] < cta - 1e-3]
        if price and cta - hook_end > 0.5:
            texts.append({"text": price, "start": max(hook_end, cta - 3), "end": cta, "style": "price"})
        texts.append({"text": script["cta"], "start": cta, "end": total, "style": "cta"})
        texts.append({"text": plan_sales.ai_label_text(), "start": 0.0, "end": total, "style": "label"})
        data = {"version": 1, "canvas": {"width": 1080, "height": 1920, "fps": FPS}, "clips": clips,
                "audio": {"voice": v["voice"], "music": music, "source_volume": 0.0, "music_volume": 0.1},
                "texts": texts,
                "metadata": {"template": "avatar_ban_hang", "variant": k, "hook": script["hooks"][k - 1],
                             "music": song.name if song else None, "source": "plan_avatar",
                             "ai_disclosure": plan_sales.ai_metadata()}}
        try:
            timeline = load_timeline(data)
        except TimelineError as err:
            raise StationError(f"Lập Timeline phiên bản {k} lỗi: {err}") from None
        path = out_dir / f"timeline_v{k}.json"
        dump_timeline(timeline, path)
        paths.append(ctx.relpath(Path(path)))
    ctx.data["plan_avatar"] = {"timelines": paths, "template": "avatar_ban_hang"}
    logger.bind(job_id=ctx.job_id, station="plan_avatar").info("{} Timeline", len(paths))
    return StationResult()


station("plan_avatar")(run_plan_avatar)
