"""Trạm `caption` (M6): dòng phụ đề kèm mốc từng từ cho karaoke.

Mỗi câu trong timeline giọng đọc (trạm `tts`) được ngắt dòng bằng `wrap_line`
(≤ 26 ký tự, không tách từ ghép) rồi gán mốc cho từng từ:
- `syllable` (mặc định): chia thời gian câu theo âm tiết;
- `whisper`: chép lại file của từng câu bằng faster-whisper, lấy mốc từ theo
  thứ tự rồi gắn vào chữ gốc (phụ đề giữ "199k" dù giọng đọc "một trăm…");
  số từ lệch thì câu đó lùi về `syllable`.
"""

from __future__ import annotations

from loguru import logger

from app.xvai.pipeline.context import JobContext
from app.xvai.pipeline.station import StationError, StationResult, station
from app.xvai.stations import transcribe
from app.xvai.subtitle_wrap import wrap_line
from app.xvai.syllable_timing import _tokens, split_by_syllables

ALIGN_MODES = ("syllable", "whisper")


def _lines_from_words(text: str, words: list[dict]) -> list[dict]:
    lines, k = [], 0
    for line_text in wrap_line(" ".join(w["w"] for w in words) if words else text):
        count = len(line_text.split())
        chunk = words[k : k + count]
        k += count
        lines.append({"text": line_text, "start": chunk[0]["start"], "end": chunk[-1]["end"], "words": chunk})
    return lines


def lines_for_sentence(text: str, start: float, end: float) -> list[dict]:
    return _lines_from_words(text, split_by_syllables(text, start, end))


def _whisper_model():
    conf = transcribe.load_config()
    name, device, compute = transcribe.choose_model(conf)
    return transcribe.load_model(name, device, compute, allow_download=bool(conf.get("allow_download")))


def _whisper_words(model, path) -> list[tuple[float, float]]:
    segments, _ = model.transcribe(str(path), language="vi", word_timestamps=True)
    out = []
    for seg in segments:
        for w in seg.words or []:
            if w.word.strip():
                out.append((float(w.start), float(w.end)))
    return out


def run_caption(ctx: JobContext, params: dict) -> StationResult:
    tts = ctx.data.get("tts")
    if not tts or not tts.get("variants"):
        raise StationError("Chưa có giọng đọc (trạm tts phải chạy trước)")
    align = str(params.get("align") or "syllable")
    if align not in ALIGN_MODES:
        raise StationError(f"align phải là một trong {', '.join(ALIGN_MODES)}")
    log = logger.bind(job_id=ctx.job_id, station="caption")
    notes: list[str] = []
    sentences = {s["id"]: s for s in tts["sentences"]}

    # Mốc từ tương đối với đầu câu, tính một lần cho mỗi câu (dùng lại cho mọi phiên bản).
    relative: dict[str, list[tuple[float, float]] | None] = {}
    model = None
    if align == "whisper":
        try:
            model = _whisper_model()
        except transcribe.ModelMissingError as err:
            notes.append(f"Không dùng được Whisper ({err}), chia mốc theo âm tiết")
            align = "syllable"
    mismatched = False
    if model is not None:
        for sid, s in sentences.items():
            try:
                found = _whisper_words(model, ctx.resolve(s["audio"]))
            except Exception as err:
                found = []
                notes.append(f"Whisper lỗi ở câu {sid}: {str(err)[:150]}")
            if len(found) == len(_tokens(s["text"])):
                relative[sid] = found
            else:
                relative[sid] = None
                mismatched = True
                notes.append(f"Câu {sid}: Whisper nghe {len(found)} từ, chữ có {len(_tokens(s['text']))} từ; "
                             "chia mốc theo âm tiết")

    variants = []
    for v in tts["variants"]:
        lines: list[dict] = []
        for item in v["timeline"]:
            text = sentences[item["id"]]["text"]
            rel = relative.get(item["id"])
            if rel:
                base = item["start"]
                words = [{"w": tok, "start": round(base + a, 3), "end": round(base + max(b, a + 0.01), 3)}
                         for tok, (a, b) in zip(_tokens(text), rel)]
                lines += _lines_from_words(text, words)
            else:
                lines += lines_for_sentence(text, item["start"], item["end"])
        variants.append({"variant": v["variant"], "lines": lines})

    ctx.data["caption"] = {"variants": variants, "align": align}
    log.info("{} phiên bản phụ đề ({})", len(variants), align)
    fallback = "syllable" if (params.get("align") == "whisper" and (align != "whisper" or mismatched)) else None
    return StationResult(fallback=fallback, notes=notes)


station("caption")(run_caption)
