"""Trạm `highlights` (M9): chọn 3–15 đoạn 15–60 giây hay nhất của video dài.

Có lời chép (`transcribe`): cửa sổ ghép từ các câu liền nhau, điểm = mật độ từ khóa
chốt đơn + số lần nhắc giá + độ to trung bình (chuẩn hóa) + thưởng câu mở đầu.
Không có lời chép: cửa sổ cố định, điểm = độ to. Chọn tham lam, không chồng nhau.
Tiêu đề: LLM nếu đã cấu hình, không thì rút từ câu có từ khóa.
"""

from __future__ import annotations

import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from string import Template

import yaml
from loguru import logger

from app.xvai import cost
from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.media import current_media
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.vi_text import to_nfc

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "xvai" / "highlights.yaml"
_PRICE = re.compile(r"\b\d[\d.,]*\s*(?:k|nghìn|ngàn|đồng|đ|triệu|%)(?!\w)|\b(?:nghìn|ngàn)\b", re.IGNORECASE)
RATE = 8000


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text("utf-8"))


@lru_cache(maxsize=1)
def _keyword_patterns() -> tuple[tuple[re.Pattern, float], ...]:
    return tuple((re.compile(rf"(?<!\w){re.escape(to_nfc(k).lower())}(?!\w)"), float(w))
                 for k, w in load_config()["keywords"].items())


def keyword_score(text: str) -> float:
    low = to_nfc(text).lower()
    score = sum(w * len(p.findall(low)) for p, w in _keyword_patterns())
    return score + load_config()["price_weight"] * len(_PRICE.findall(low))


def loudness_per_second(path: Path, timeout: int = 1800) -> list[float]:
    """RMS từng giây (0–1), đọc theo dòng để không giữ cả file dài trong RAM."""
    import numpy as np

    args = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-i", str(path), "-vn",
            "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    out: list[float] = []
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while chunk := proc.stdout.read(RATE * 2):
            data = np.frombuffer(chunk[: len(chunk) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
            out.append(float(math.sqrt(float((data**2).mean()))) if len(data) else 0.0)
    finally:
        proc.stdout.close()
        proc.wait(timeout=timeout)
    return out


def _energy(levels: list[float], a: float, b: float) -> float:
    if not levels:
        return 0.0
    part = levels[int(a) : max(int(a) + 1, int(math.ceil(b)))]
    mean = sum(levels) / len(levels)
    spread = math.sqrt(sum((x - mean) ** 2 for x in levels) / len(levels)) or 1.0
    return (sum(part) / max(1, len(part)) - mean) / spread


def split_sentences(segments: list[dict], max_seconds: float = 8.0, pause: float = 0.7) -> list[dict]:
    """Whisper có khi trả một đoạn dài 30 giây: tách theo dấu câu, chỗ nghỉ, hoặc quá dài,
    để đoạn cắt bắt đầu và kết thúc đúng ranh giới câu."""
    out: list[dict] = []
    for seg in segments:
        words = seg.get("words") or []
        if not words:
            out.append(seg)
            continue
        group: list[dict] = []
        for i, w in enumerate(words):
            group.append(w)
            nxt = words[i + 1] if i + 1 < len(words) else None
            if (nxt is None or w["w"][-1] in ".!?" or nxt["start"] - w["end"] >= pause
                    or nxt["end"] - group[0]["start"] > max_seconds):
                out.append({"src": seg["src"], "start": group[0]["start"], "end": w["end"],
                            "text": " ".join(x["w"] for x in group), "words": group})
                group = []
    return out


def _windows_from_speech(segments: list[dict], duration: float, lo: float, hi: float) -> list[dict]:
    conf = load_config()
    windows = []
    for i, first in enumerate(segments):
        a = max(0.0, first["start"] - 0.2)
        texts = []
        for seg in segments[i:]:
            b = min(duration, seg["end"] + 0.3)
            if b - a > hi:
                break
            texts.append(seg["text"])
            if b - a < lo:
                continue
            text = " ".join(texts)
            length = b - a
            score = keyword_score(text) / length * 20  # mật độ trên 20 giây
            if keyword_score(first["text"]) > 0:
                score += conf["start_bonus"]
            windows.append({"start": round(a, 3), "end": round(b, 3), "text": text, "score": score})
    return windows


def _windows_fixed(duration: float, lo: float, hi: float) -> list[dict]:
    size = min(hi, max(lo, 30.0))
    step = size / 2
    out, a = [], 0.0
    while a + lo <= duration + 1e-6:
        b = min(duration, a + size)
        if b - a >= lo - 1e-6:
            out.append({"start": round(a, 3), "end": round(b, 3), "text": "", "score": 0.0})
        a += step
    return out


def pick_segments(windows: list[dict], count: int) -> list[dict]:
    """Chọn theo điểm giảm dần, bỏ cửa sổ chồng lên đoạn đã chọn."""
    chosen: list[dict] = []
    for w in sorted(windows, key=lambda x: (-x["score"], x["start"])):
        if len(chosen) >= count:
            break
        if all(w["end"] <= c["start"] or w["start"] >= c["end"] for c in chosen):
            chosen.append(w)
    return sorted(chosen, key=lambda x: x["start"])


def pick_enough(windows: list[dict], count: int, lo: float, hi: float) -> list[dict]:
    """Như `pick_segments`; thiếu đoạn thì siết độ dài tối đa dần để một đoạn dài không
    chiếm chỗ của đoạn khác. Trả lần chọn được nhiều đoạn nhất (ưu tiên đoạn dài hơn)."""
    best: list[dict] = []
    for cap in (hi, (lo + hi) / 2, lo * 1.6, lo * 1.2):
        chosen = pick_segments([w for w in windows if w["end"] - w["start"] <= cap], count)
        if len(chosen) > len(best):
            best = chosen
        if len(best) >= count:
            break
    return best


def _headline_fallback(text: str, limit: int) -> str:
    """Câu, hoặc chuỗi vế câu liền nhau, nhiều từ khóa nhất mà vừa `limit` ký tự."""
    options: list[str] = []
    for sentence in re.split(r"[.!?]+(?=\s|$)|\n+", text):
        clauses = [c.strip() for c in re.split(r",\s+", sentence) if c.strip(" ,")]
        options += [", ".join(clauses[i:j]) for i in range(len(clauses)) for j in range(i + 1, len(clauses) + 1)]
    if not options:
        return "Xem ngay kẻo lỡ"
    fits = [o for o in options if len(o) <= limit]
    # Vế ngắn toàn lời chào thì thà cắt bớt câu có khuyến mãi còn hơn.
    if max(map(keyword_score, fits), default=0) == 0 < max(map(keyword_score, options)):
        fits = []
    best = max(fits or options, key=lambda o: (keyword_score(o), len(o) if fits else -len(o)))
    if len(best) > limit:
        best = best[: limit - 1].rsplit(" ", 1)[0] + "…"
    return best[:1].upper() + best[1:]


def _headlines_llm(ctx: JobContext, items: list[dict], limit: int) -> list[str] | None:
    from app.xvai.stations.script import _loads_lenient, call_llm, llm_ready, llm_usd, load_prompts

    if not llm_ready(ctx):
        return None
    listing = "\n".join(f"Đoạn {i}: {it['text'][:600]}" for i, it in enumerate(items, 1))
    prompt = Template(load_prompts()["headline_user"]).safe_substitute(
        max_chars=limit, segments=listing, count=len(items))
    data = _loads_lenient(call_llm(ctx, prompt))
    cost.record(ctx, "highlights", "llm", usd=llm_usd(ctx))
    heads = [to_nfc(str(h)).strip().strip('"“”') for h in (data.get("headlines") or [])]
    if len(heads) != len(items) or not all(heads):
        raise ValueError("thiếu tiêu đề")
    return [h if len(h) <= limit else _headline_fallback(h, limit) for h in heads]


def run_highlights(ctx: JobContext, params: dict) -> StationResult:
    conf = load_config()
    lo, hi = float(conf["min_seconds"]), float(conf["max_seconds"])
    count = int(params.get("count") or 5)
    if not 1 <= count <= 15:
        raise StationError("Số clip phải từ 1 đến 15")
    log = logger.bind(job_id=ctx.job_id, station="highlights")
    videos = [m for m in current_media(ctx) if m.get("kind") == "video"]
    if not videos:
        raise StationError("Cần một video dài (livestream hoặc video quay dài)")
    segments = (ctx.data.get("transcribe") or {}).get("segments") or []
    notes: list[str] = []
    windows: list[dict] = []
    for item in videos:
        duration = float(item["duration"])
        if duration < lo:
            notes.append(f"«{item['original_name']}» ngắn hơn {lo:g} giây, bỏ qua")
            continue
        speech = split_sentences([s for s in segments if s["src"] == item["path"]])
        found = _windows_from_speech(speech, duration, lo, hi) if speech else []
        if not found:
            found = _windows_fixed(duration, lo, hi)
        levels = loudness_per_second(ctx.resolve(item["path"])) if item.get("has_audio") else []
        for w in found:
            w["src"] = item["path"]
            w["score"] = round(w["score"] + conf["energy_weight"] * _energy(levels, w["start"], w["end"]), 4)
        windows += found
    if not windows:
        raise StationError(f"Video quá ngắn để cắt clip: cần ít nhất {lo:g} giây")

    chosen: list[dict] = []
    for item in videos:  # chọn trong từng video, rồi lấy điểm cao nhất toàn bộ
        chosen += pick_enough([w for w in windows if w["src"] == item["path"]], count, lo, hi)
    chosen = sorted(sorted(chosen, key=lambda w: -w["score"])[:count], key=lambda w: (w["src"], w["start"]))
    if len(chosen) < count:
        notes.append(f"Chỉ tìm được {len(chosen)} đoạn không chồng nhau (yêu cầu {count})")

    limit = int(conf["headline_max_chars"])
    fallback = None if segments else "khong_chep_loi"
    heads = None
    try:
        heads = _headlines_llm(ctx, chosen, limit) if segments else None
    except Exception as err:  # LLM lỗi: dùng câu có từ khóa
        notes.append(f"LLM đặt tiêu đề lỗi, dùng câu trong video: {str(err)[:150]}")
    for i, w in enumerate(chosen):
        w["headline"] = heads[i] if heads else _headline_fallback(w["text"], limit)
    ctx.data["highlights"] = {"segments": chosen, "headline_source": "llm" if heads else "loi_chep"}
    log.info("chọn {} đoạn từ {} cửa sổ", len(chosen), len(windows))
    return StationResult(fallback=fallback, notes=notes)


station("highlights")(run_highlights)
