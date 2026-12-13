"""Trạm `plan_sales` (M8): lập Timeline cho từng phiên bản hook theo mẫu dựng.

Logic nghiệp vụ nằm ở đây, bộ dựng chỉ đọc Timeline:
- phiên bản k dùng `random.Random(f"{job_id}:{k}")`, nên chạy lại ra giống hệt;
- cảnh hook là cảnh `score` cao thứ k; thân bài là các cảnh còn lại (xáo hoặc giữ
  thứ tự), lặp lại tới đủ độ dài giọng + 0,5 s đuôi, cảnh cuối cắt cho khớp;
- chữ: hook, phụ đề karaoke (trừ câu hook và CTA), giá, CTA, nhãn AI, phần thêm
  của mẫu (đánh số, đếm ngược, so sánh trước/sau);
- nhạc chọn trong `music_dir`, mỗi phiên bản một bài khi có ≥ 2 bài.
"""

from __future__ import annotations

import math
import os
import random
import shutil
from pathlib import Path

from loguru import logger

from app.xvai.ai_flags import ai_label_on
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.pipeline.timeline import TimelineError, dump_timeline, load_timeline
from app.xvai.stations import shop_brand
from app.xvai.templates import SalesTemplate, TemplateError, load_template

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MUSIC_DIR = ROOT / "resource" / "songs"
MUSIC_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
TAIL = 0.5
TD = 0.3  # transition_duration mặc định của Timeline
MIN_CLIP = 1.0
IMAGE_SHOT = 3.0


def _shots(ctx: JobContext, media: list[dict]) -> list[dict]:
    shots = (ctx.data.get("scenes") or {}).get("shots")
    if shots:
        return shots
    return [{"src": m["path"], "in": 0.0, "out": IMAGE_SHOT if m["kind"] == "image" else m["duration"],
             "kind": m["kind"], "crop_x": 0.5, "score": 0.0} for m in media]


def music_dir(params: dict) -> Path:
    """Thư mục nhạc nền. Production đặt `XVAI_MUSIC_DIR` trỏ tới nhạc có quyền dùng thương mại,
    vì nhạc kèm repo gốc không rõ giấy phép (docs/xvai/hướng-dẫn-triển-khai.md)."""
    return Path(params.get("music_dir") or os.environ.get("XVAI_MUSIC_DIR") or DEFAULT_MUSIC_DIR)


def _songs(music_dir: Path) -> list[Path]:
    if not music_dir.is_dir():
        return []
    return sorted(p for p in music_dir.iterdir() if p.is_file() and p.suffix.lower() in MUSIC_EXT)


class _Planner:
    def __init__(self, tpl: SalesTemplate, shots: list[dict], rooms: dict[str, float]):
        self.tpl, self.shots, self.rooms = tpl, shots, rooms
        self.overlap = TD if tpl.body.transition != "none" else 0.0

    def clip(self, shot: dict, length: float, **extra) -> dict:
        body = self.tpl.body
        return {"src": shot["src"], "in": round(shot["in"], 3), "out": round(shot["in"] + length, 3),
                "fit": body.fit, "crop_x": shot.get("crop_x", 0.5), "zoom": body.zoom,
                "transition": body.transition} | extra

    def room(self, clip: dict) -> float:
        return self.rooms.get(clip["src"], math.inf) - clip["in"]

    def fill(self, clips: list[dict], pool: list[int], total: float) -> list[dict]:
        """Thêm cảnh tới đúng `total` giây. Tính trước để phần còn lại luôn đủ một cảnh
        ≥ MIN_CLIP (không bao giờ phải cắt ngắn cảnh đã đặt)."""
        ov = self.overlap
        pos = sum(c["out"] - c["in"] for c in clips) - ov * (len(clips) - 1)
        def long_enough(ids):
            return [i for i in ids if self.shots[i]["out"] - self.shots[i]["in"] >= MIN_CLIP]

        # Cảnh ngắn hơn MIN_CLIP chỉ dùng khi không còn cảnh nào đủ dài (kể cả cảnh hook).
        usable = long_enough(pool) or long_enough(range(len(self.shots))) or pool
        min_gain = MIN_CLIP - ov  # thời lượng một cảnh tối thiểu đóng góp vào video
        k = 0
        while total - pos > 1e-6:
            remaining = total - pos
            shot = self.shots[usable[k % len(usable)]]
            k += 1
            length = min(self.tpl.body.max_shot, shot["out"] - shot["in"])
            if length - ov >= remaining - 1e-6:
                length = remaining + ov  # cảnh cuối: vừa khít
            elif remaining - (length - ov) < min_gain:
                # Phần còn lại sẽ quá ngắn: chừa đúng một cảnh tối thiểu, hoặc lấy hết.
                length = remaining - min_gain + ov
                if length < MIN_CLIP:
                    length = remaining + ov
            length = max(length, MIN_CLIP)
            room = self.rooms.get(shot["src"], math.inf) - shot["in"]
            if length > room + 1e-6:
                if k > 4 * len(usable):  # không cảnh nào đủ dài: dùng hết phần còn của nguồn
                    length = max(room, MIN_CLIP)
                else:
                    continue
            clips.append(self.clip(shot, length))
            pos += length - ov
        clips[-1]["transition"] = "none"
        return clips


def _texts(tpl: SalesTemplate, script: dict, k: int, timeline: list[dict], lines: list[dict],
           total: float, price: str, ai_label: bool, split_at: tuple[float, float] | None) -> list[dict]:
    by_id = {x["id"]: x for x in timeline}
    hook_end = timeline[0]["end"]
    cta_start = by_id["cta"]["start"] if "cta" in by_id else total
    texts = [{"text": script["hooks"][k - 1], "start": 0.0, "end": hook_end, "style": "hook"}]
    for line in lines:
        if hook_end - 1e-3 <= line["start"] < cta_start - 1e-3:
            texts.append({"text": line["text"], "start": line["start"], "end": line["end"],
                          "style": "caption", "words": line.get("words")})
    if tpl.price.show and price:
        if tpl.extras.countdown:
            span = (hook_end, total)
        elif tpl.price.at == "after_hook":
            span = (hook_end, min(hook_end + tpl.price.seconds, total))
        else:
            span = (max(hook_end, cta_start - tpl.price.seconds), cta_start)
        if span[1] > span[0]:
            texts.append({"text": price, "start": span[0], "end": span[1], "style": "price"})
    if tpl.extras.numbered:
        for n in (1, 2, 3):
            item = by_id.get(f"body_{n}")
            if item:
                texts.append({"text": str(n), "start": item["start"], "end": item["end"], "style": "title"})
    if tpl.extras.countdown:
        for i, num in enumerate(("3", "2", "1")):
            start = cta_start - 3 + i
            if start >= hook_end:
                texts.append({"text": num, "start": start, "end": start + 1, "style": "title"})
    if split_at:
        texts.append({"text": "TRƯỚC / SAU", "start": split_at[0], "end": split_at[1], "style": "title"})
    texts.append({"text": script["cta"], "start": cta_start, "end": total, "style": "cta"})
    if ai_label:
        texts.append({"text": ai_label_text(), "start": 0.0, "end": total, "style": "label"})
    return [t | {"start": round(t["start"], 3), "end": round(t["end"], 3)} for t in texts]


def ai_label_text() -> str:
    """Chữ nhãn AI vẽ trên video (config/xvai/bao_cao.yaml)."""
    from app.xvai.stations.export import load_labels

    return load_labels()["ai_label_text"]


def ai_metadata() -> str:
    """Chữ nhãn AI ghi vào metadata MP4; bộ dựng chỉ chép từ Timeline."""
    from app.xvai.stations.export import load_labels

    return load_labels()["ai_metadata"]


def run_plan_sales(ctx: JobContext, params: dict) -> StationResult:
    try:
        tpl = load_template(str(params.get("template") or "hook_can_canh"))
    except TemplateError as err:
        raise StationError(str(err)) from None
    tts, cap, script = ctx.data.get("tts"), ctx.data.get("caption"), ctx.data.get("script")
    if not (tts and tts.get("variants") and script):
        raise StationError("Thiếu kịch bản hoặc giọng đọc (trạm script và tts phải chạy trước)")
    media = current_media(ctx)
    if not media:
        raise StationError("Không có clip hay ảnh nào để dựng")
    notes: list[str] = []
    fallback = None
    if tpl.extras.split_compare and len(media) < 2:
        notes.append("Mẫu so sánh trước – sau cần ít nhất 2 clip hoặc ảnh; đã dùng mẫu Hook cận cảnh")
        tpl = load_template("hook_can_canh")
        fallback = "mau_hook_can_canh"
    canvas = tpl.canvas.model_dump() | dict(params.get("canvas") or {})
    price = str(params.get("price") or "").strip()
    ai_label = ai_label_on(ctx, params.get("ai_label", True))

    brand, brand_notes = shop_brand.timeline_brand(ctx.data.get("shop"), ctx.job_dir)
    notes += brand_notes

    shots = _shots(ctx, media)
    rooms = {m["path"]: (math.inf if m["kind"] == "image" else float(m["duration"])) for m in media}
    planner = _Planner(tpl, shots, rooms)
    songs = _songs(music_dir(params))
    if not songs:
        notes.append("Không có bài nhạc nào trong thư mục nhạc, video không có nhạc nền")
    song_offset = random.Random(ctx.job_id).randrange(len(songs)) if songs else 0
    cap_by_variant = {v["variant"]: v["lines"] for v in (cap or {}).get("variants", [])}
    out_dir = ctx.job_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    for v in tts["variants"]:
        k = v["variant"]
        rng = random.Random(f"{ctx.job_id}:{k}")
        total = round(v["duration"] + TAIL, 3)
        timeline = v["timeline"]
        hook_end = timeline[0]["end"]

        ranked = sorted(range(len(shots)), key=lambda i: (-shots[i].get("score", 0.0), i))
        # Cảnh hook phải đủ MIN_CLIP trong nguồn; chỉ khi mọi cảnh đều ngắn mới dùng
        # cảnh ngắn (bộ dựng giữ khung cuối cho đủ độ dài).
        ranked = [i for i in ranked if shots[i]["out"] - shots[i]["in"] >= MIN_CLIP] or ranked
        hook_idx = ranked[(k - 1) % len(ranked)]
        hook_shot = shots[hook_idx]
        hook_len = min(tpl.hook.max_seconds, max(hook_end, MIN_CLIP))
        hook_len = min(hook_len, max(MIN_CLIP, rooms.get(hook_shot["src"], math.inf) - hook_shot["in"]))
        clips = [planner.clip(hook_shot, hook_len)]

        split_at = None
        if tpl.extras.split_compare:
            a, b = media[0], media[1]
            length = min(tpl.body.max_shot, rooms[a["path"]], rooms[b["path"]],
                         IMAGE_SHOT if math.isinf(min(rooms[a["path"]], rooms[b["path"]])) else math.inf)
            start = hook_len - planner.overlap
            clips.append(planner.clip({"src": a["path"], "in": 0.0}, length, layout="split",
                                      src_b=b["path"], in_b=0.0, out_b=round(length, 3)))
            split_at = (start, start + length)

        pool = [i for i in range(len(shots)) if i != hook_idx] or [hook_idx]
        if tpl.body.order == "shuffle":
            rng.shuffle(pool)
        clips = planner.fill(clips, pool, total)

        music = None
        song_name = None
        if songs:
            song = songs[(song_offset + k - 1) % len(songs)]
            idx = songs.index(song)
            dst = ctx.temp_dir("plan_sales") / f"nhac_{idx:02d}{song.suffix.lower()}"
            if not dst.exists():
                shutil.copyfile(song, dst)
            music, song_name = ctx.relpath(dst), song.name

        data = {
            "version": 1,
            "canvas": canvas,
            "clips": clips,
            "audio": {"voice": v["voice"], "music": music, "source_volume": tpl.audio.source_volume,
                      "music_volume": tpl.audio.music_volume, "auto_ducking": True},
            "texts": _texts(tpl, script, k, timeline, cap_by_variant.get(k, []), total, price, ai_label, split_at),
            **({"brand": brand} if brand else {}),
            "metadata": {"template": tpl.id, "variant": k, "hook": script["hooks"][k - 1], "music": song_name,
                         "source": "plan_sales", **({"ai_disclosure": ai_metadata()} if ai_label else {})},
        }
        try:
            t = load_timeline(data)
        except TimelineError as err:
            raise StationError(f"Lập Timeline phiên bản {k} lỗi: {err}") from None
        path = out_dir / f"timeline_v{k}.json"
        dump_timeline(t, path)
        paths.append(ctx.relpath(path))

    ctx.data["plan_sales"] = {"timelines": paths, "template": tpl.id}
    logger.bind(job_id=ctx.job_id, station="plan_sales").info("{} Timeline theo mẫu {}", len(paths), tpl.id)
    return StationResult(fallback=fallback, notes=notes)


station("plan_sales")(run_plan_sales)
